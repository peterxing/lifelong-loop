"""Build every material in the game. Run inside Unreal:

    tools\\unreal\\headless.ps1 -Python tools\\unreal\\materials.py

Colours come from vertex colours or from the pictures the map builder paints. One shared set of
dials (MPC_City) tells every material how dark, how wet and how windy it is.
"""
import unreal

mel = unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
lib = unreal.EditorAssetLibrary
P = unreal.MaterialProperty
F1, F2, F3, F4 = (getattr(unreal.CustomMaterialOutputType, f"CMOT_FLOAT{i}") for i in (1, 2, 3, 4))


def asset(path, cls, factory):
    if lib.does_asset_exist(path):
        return lib.load_asset(path)
    folder, name = path.rsplit("/", 1)
    return tools.create_asset(name, folder, cls, factory)


def tex(name):
    t = lib.load_asset(f"/Game/Textures/{name}")
    if not t:
        raise RuntimeError(f"Texture {name} hasn't been imported yet")
    return t


# ------------------------------------------------------------------ shared dials
mpc = asset("/Game/Materials/MPC_City", unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
rows = list(mpc.get_editor_property("scalar_parameters"))
have = {str(r.get_editor_property("parameter_name")) for r in rows}
for n, v in (("Night", 0.0), ("Wet", 0.0), ("Wind", 0.6), ("Glow", 1.0), ("Cover", 0.2)):
    if n not in have:
        r = unreal.CollectionScalarParameter()
        r.set_editor_property("parameter_name", n)
        r.set_editor_property("default_value", v)
        rows.append(r)
if len(rows) != len(have):
    mpc.set_editor_property("scalar_parameters", rows)
    lib.save_loaded_asset(mpc)
arrows = list(mpc.get_editor_property("vector_parameters"))
if "Way" not in {str(r.get_editor_property("parameter_name")) for r in arrows}:
    # Where the camera is looking, and how wide a gap to keep in the leaves (0 for none). See M_Leaf.
    r = unreal.CollectionVectorParameter()
    r.set_editor_property("parameter_name", "Way")
    r.set_editor_property("default_value", unreal.LinearColor(0, 0, 0, 0))
    mpc.set_editor_property("vector_parameters", arrows + [r])
    lib.save_loaded_asset(mpc)


class Mat:
    """A small helper for writing materials as code."""

    def __init__(self, name, **props):
        self.m = asset(f"/Game/Materials/{name}", unreal.Material, unreal.MaterialFactoryNew())
        mel.delete_all_material_expressions(self.m)
        for k, v in props.items():
            self.m.set_editor_property(k, v)
        self.row = 0

    def node(self, cls, **props):
        self.row += 1
        e = mel.create_material_expression(self.m, getattr(unreal, "MaterialExpression" + cls), -1200 + (self.row % 5) * 180, self.row * 90)
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    def scalar(self, name, v):
        return self.node("ScalarParameter", parameter_name=name, default_value=v)

    def colour(self, name, r, g, b):
        return self.node("VectorParameter", parameter_name=name, default_value=unreal.LinearColor(r, g, b, 1))

    def dial(self, name):
        return self.node("CollectionParameter", collection=mpc, parameter_name=name)

    def picture(self, name, param, uv=None, kind="COLOR"):
        s = self.node("TextureSampleParameter2D", parameter_name=param, texture=tex(name), sampler_type=getattr(unreal.MaterialSamplerType, "SAMPLERTYPE_" + kind))
        if uv is not None:
            self.wire(uv, s, "UVs")
        return s

    def world(self, metres):
        """World position east/south, tiled every so many metres."""
        w = self.node("WorldPosition")
        k = self.node("ComponentMask", r=True, g=True, b=False, a=False)
        self.wire(w, k, "")
        d = self.node("Divide", const_b=metres * 100.0)
        self.wire(k, d, "A")
        return d

    def around(self, metres):
        """The object's own space, tiled every so many metres, so the pattern travels with whatever moves.
        Sliding it sideways with height keeps upright walls from streaking."""
        p = self.node("TransformPosition", transform_source_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD, transform_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_INSTANCE)
        self.wire(self.node("WorldPosition"), p, "")
        flat, up = self.node("ComponentMask", r=True, g=True, b=False, a=False), self.node("ComponentMask", r=False, g=False, b=True, a=False)
        self.wire(p, flat, "")
        self.wire(p, up, "")
        lean = self.node("Multiply")
        self.wire(up, lean, "A")
        self.wire(self.node("Constant2Vector", r=0.5, g=0.87), lean, "B")
        both = self.node("Add")
        self.wire(flat, both, "A")
        self.wire(lean, both, "B")
        d = self.node("Divide", const_b=metres * 100.0)
        self.wire(both, d, "A")
        return d

    def wire(self, a, b, pin):
        node, out = a if isinstance(a, tuple) else (a, "")
        if not mel.connect_material_expressions(node, out, b, pin):
            raise RuntimeError(f"{self.m.get_name()}: couldn't connect {node.get_name()}.{out} to {b.get_name()}.{pin}")

    def code(self, text, out, inputs, more=()):
        """HLSL with named inputs. `more` lists extra outputs as (name, type)."""
        e = self.node("Custom", code=text.strip(), output_type=out)
        pins = []
        for n in inputs:
            c = unreal.CustomInput()
            c.set_editor_property("input_name", n)
            pins.append(c)
        e.set_editor_property("inputs", pins)
        extra = []
        for n, t in more:
            c = unreal.CustomOutput()
            c.set_editor_property("output_name", n)
            c.set_editor_property("output_type", t)
            extra.append(c)
        if extra:
            e.set_editor_property("additional_outputs", extra)
        for n, src in inputs.items():
            self.wire(src, e, n)
        return e

    def out(self, src, prop):
        node, pin = src if isinstance(src, tuple) else (src, "")
        if not mel.connect_material_property(node, pin, prop):
            raise RuntimeError(f"{self.m.get_name()}: couldn't connect to {prop}")

    def done(self):
        mel.recompile_material(self.m)
        lib.save_loaded_asset(self.m)
        unreal.log(f"LL material {self.m.get_name()}")
        return self.m


def instance(path, parent, scalars=None, textures=None, colours=None):
    mi = asset(path, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent)
    for k, v in (scalars or {}).items():
        mel.set_material_instance_scalar_parameter_value(mi, k, v)
    for k, v in (textures or {}).items():
        mel.set_material_instance_texture_parameter_value(mi, k, tex(v))
    for k, v in (colours or {}).items():
        mel.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*v, 1))
    mel.update_material_instance(mi)
    lib.save_loaded_asset(mi)
    return mi


NANITE = dict(used_with_nanite=True, used_with_instanced_static_meshes=True)

# ------------------------------------------------------------------ the sky
# The engine's atmosphere behind, and one layer of clouds painted on a flat ceiling far overhead.
m = Mat("M_Sky", shading_model=unreal.MaterialShadingModel.MSM_UNLIT, two_sided=True, is_sky=True)
clouds = m.node("TextureObjectParameter", parameter_name="Clouds", texture=tex("T_Clouds"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
e = m.code("""
#define SKY_PUFF(q) (Texture2DSample(Tex, TexSampler, (q) * 0.105 + w).r * 0.78 + Texture2DSample(Tex, TexSampler, (q) * 0.46 + w * 2.1).g * 0.32)
float3 v = -Cam;
float2 w = T * float2(0.00085, 0.0003) * (0.6 + Wind);
float2 p = v.xy / (max(v.z, 0.0) + 0.15);
float3 sky = View + Disk;
float high = Texture2DSample(Tex, TexSampler, p * float2(0.045, 0.06) + w * 0.5).b;
sky = lerp(sky, SunE * 0.17 + Amb * 1.1, high * 0.34 * (1.0 - Cover) * saturate(v.z * 5.0));

float d = SKY_PUFF(p);
float edge = lerp(0.62, 0.30, Cover);
float c = smoothstep(edge, edge + lerp(0.17, 0.36, Cover), d);
float2 s = normalize(Sun.xy + 0.0001) * 0.22 * (1.15 - 0.6 * saturate(Sun.z));
float thick = smoothstep(edge, edge + 0.44, d);
float lit = saturate(0.66 + (d - SKY_PUFF(p + s)) * 2.4 - thick * 0.34) * lerp(1.0, 0.45, Cover);
float ahead = pow(saturate(dot(v, Sun)), 7.0) * (1.0 - thick) * (1.0 - Cover * 0.8);
float3 body = SunE * (lit * 0.30 + ahead * 0.6) + Amb * (1.35 - 0.5 * thick) + MoonE * (0.35 + 0.4 * lit);
c *= smoothstep(0.01, 0.15, v.z);
float3 col = lerp(sky, body, c * 0.97);

float3 g = floor(v * 620.0);
float h = frac(sin(dot(g, float3(12.9898, 78.233, 37.719))) * 43758.5453);
col += Night * (1.0 - c) * step(0.99955, h) * smoothstep(0.10, 0.5, v.z) * 0.16;
col += Night * float3(0.050, 0.034, 0.022) * pow(1.0 - saturate(v.z), 7.0) * (1.0 + 1.2 * c);
return col;
""", F3, dict(Tex=clouds, Cam=m.node("CameraVectorWS"), T=m.node("Time"), View=m.node("SkyAtmosphereViewLuminance"), Disk=m.node("SkyAtmosphereLightDiskLuminance"), SunE=m.node("SkyAtmosphereLightIlluminanceOnGround", light_index=0),
              MoonE=m.node("SkyAtmosphereLightIlluminanceOnGround", light_index=1), Amb=m.node("SkyAtmosphereDistantLightScatteredLuminance"), Sun=m.node("SkyAtmosphereLightDirection", light_index=0), Night=m.dial("Night"), Wind=m.dial("Wind"), Cover=m.dial("Cover")))
m.out(e, P.MP_EMISSIVE_COLOR)
m.done()

# ------------------------------------------------------------------ walls
m = Mat("M_Facade", **NANITE)
uv0, uv1, vc = m.node("TextureCoordinate"), m.node("TextureCoordinate", coordinate_index=1), m.node("VertexColor")
c, k, n = m.picture("T_HDB_Win_C", "Colour", uv0), m.picture("T_HDB_Win_M", "Mask", uv0, "MASKS"), m.picture("T_HDB_Win_N", "Normal", uv0, "NORMAL")
night, wet, glow = m.dial("Night"), m.dial("Wet"), m.dial("Glow")
e = m.code("""
float3 paint = pow(max(VC, 0.0001), 2.2);
float3 base = C * lerp(float3(1, 1, 1), paint, CA) * Wash;
AO = M.g * lerp(0.55, 1.0, VA);
Rough = lerp(M.r, M.r * 0.55, Wet * 0.7);

float2 g = UV * 4.0;
float2 cell = floor(g + 0.0005) + floor(Seed.x * 977.0);
float h = frac(sin(dot(cell, float2(12.9898, 78.233))) * 43758.5453);
float h2 = frac(h * 57.31), h3 = frac(h * 173.7);
float row = frac(sin(cell.y * 91.17 + Seed.x * 311.0) * 4375.85);
float on = lerp(step(0.52, h), step(0.34, row) * step(0.12, h), PerFloor);
float3 warm = lerp(float3(1.0, 0.66, 0.36), float3(0.82, 0.92, 1.0), max(step(0.80, h2), PerFloor * 0.6));

// A room behind every pane: follow the line of sight into a box and see what it hits.
float glass = smoothstep(0.86, 0.96, M.b);
float3 r = -mul(Parameters.TangentToWorld, Parameters.CameraVector);
float3 d = float3(r.x / BayW, r.y / FloorH, max(-r.z, 0.06) / 4.2);
float3 p = float3(frac(g), 0.0);
float3 inv = 1.0 / (abs(d) + 0.0001);
float tx = (d.x > 0 ? 1.0 - p.x : p.x) * inv.x, ty = (d.y > 0 ? 1.0 - p.y : p.y) * inv.y, tz = inv.z;
float t = min(tx, min(ty, tz));
float3 q = p + d * t;
float3 wallc = lerp(float3(0.74, 0.67, 0.56), lerp(float3(0.52, 0.64, 0.66), float3(0.76, 0.55, 0.45), step(0.5, h3)), step(0.40, h2));
float3 room = wallc * 0.72;
if (tz <= t)
{
	room = wallc;
	room = lerp(room, float3(0.30, 0.19, 0.12), step(0.56, q.y) * step(abs(q.x - 0.25 - 0.5 * h3), 0.21));
	room = lerp(room, lerp(float3(0.75, 0.30, 0.22), float3(0.20, 0.42, 0.46), step(0.5, h)), step(abs(q.x - 0.3 - 0.4 * h2), 0.13) * step(abs(q.y - 0.34), 0.09));
}
else if (ty <= t)
{
	room = d.y > 0 ? float3(0.36, 0.25, 0.16) : float3(0.80, 0.77, 0.70) + 0.9 * step(length(q.xz - float2(0.5, 0.45)), 0.14) * on * Night;
}
room *= 1.0 - 0.6 * saturate(q.z);
float blur = saturate(length(fwidth(g)) * 1.6 - 0.15);
room = lerp(room, wallc * 0.55, blur);

float lit = on * Night * Strength * Glow * (0.55 + 0.75 * h2);
Emit = glass * room * (warm * lit * 1.9 + float3(0.055, 0.060, 0.065) * (1.0 - Night)) + (1.0 - glass) * M.b * (0.15 + C) * warm * lit;
base = lerp(base, base * 0.30, glass);
return base * lerp(0.66, 1.0, VA) * lerp(1.0, 0.82, Wet * (1.0 - M.b) * 0.6);
""", F3, dict(UV=uv0, Seed=uv1, VC=vc, VA=(vc, "A"), C=(c, "RGB"), CA=(c, "A"), M=(k, "RGB"), Night=night, Wet=wet, Glow=glow, Strength=m.scalar("Lights", 0.5), Wash=m.scalar("Wash", 0.80), BayW=m.scalar("BayWidth", 3.3), FloorH=m.scalar("FloorHeight", 2.8), PerFloor=m.scalar("PerFloor", 0.0)), [("Rough", F1), ("AO", F1), ("Emit", F3)])
m.out(e, P.MP_BASE_COLOR)
m.out((e, "Rough"), P.MP_ROUGHNESS)
m.out((e, "AO"), P.MP_AMBIENT_OCCLUSION)
m.out((e, "Emit"), P.MP_EMISSIVE_COLOR)
m.out((n, "RGB"), P.MP_NORMAL)
facade = m.done()

# ------------------------------------------------------------------ ground
m = Mat("M_Ground", **NANITE)
uv0, vc = m.node("TextureCoordinate"), m.node("VertexColor")
pic = m.picture("T_HDB_End_C", "Picture", uv0)
d1, d2, d3 = m.picture("T_GroundDetail", "Detail", m.world(4.0), "MASKS"), m.picture("T_GroundDetail", "Detail", m.world(3.2), "MASKS"), m.picture("T_GroundDetail", "Detail", m.world(6.5), "MASKS")
nz = m.picture("T_Noise", "Noise", m.world(61.0), "MASKS")
wet = m.dial("Wet")
e = m.code("""
float a = W.r, p = saturate(W.g), c = saturate(W.g * W.b);
float3 grass = Pic * float3(0.74, 0.80, 0.60) * (0.62 + 0.76 * D1.r) * (0.86 + 0.28 * Nz.g);
float3 asphalt = float3(0.115, 0.116, 0.124) * (0.72 + 0.56 * D3.b) * (0.86 + 0.28 * Nz.r);
float3 paving = float3(0.40, 0.365, 0.305) * (0.55 + 0.9 * D2.g) * (0.9 + 0.2 * Nz.g);
float3 cycle = float3(0.33, 0.115, 0.07) * (0.75 + 0.5 * D3.b);
float3 base = lerp(grass, asphalt, a);
base = lerp(base, paving, p);
base = lerp(base, cycle, c);
float puddle = saturate((Nz.b - 0.52) * 7.0) * Wet * max(a, p * 0.6);
Rough = lerp(lerp(0.92, 0.80, max(a, p)), lerp(0.42, 0.05, puddle), Wet * max(a, p));
AO = lerp(0.62, 1.0, Sky) * lerp(0.7, 1.0, VA);
return base * lerp(1.0, 0.55, Wet * max(a, p * 0.7)) * lerp(0.80, 1.0, Sky);
""", F3, dict(Pic=(pic, "RGB"), Sky=(pic, "A"), W=vc, VA=(vc, "A"), D1=(d1, "RGB"), D2=(d2, "RGB"), D3=(d3, "RGB"), Nz=(nz, "RGB"), Wet=wet), [("Rough", F1), ("AO", F1)])
m.out(e, P.MP_BASE_COLOR)
m.out((e, "Rough"), P.MP_ROUGHNESS)
m.out((e, "AO"), P.MP_AMBIENT_OCCLUSION)
m.out(m.scalar("Specular", 0.35), P.MP_SPECULAR)
ground = m.done()

# ------------------------------------------------------------------ anything coloured by its vertices
def vertex_colour(name, usage, lift=False, skin=False, lit=False):
    m = Mat(name, **usage)
    vc = m.node("VertexColor")
    # People: no pattern, and Unreal's own importer has already turned their colours into light values. Ours hasn't.
    nz = m.node("Constant3Vector", constant=unreal.LinearColor(0.5, 0.5, 0.5, 1)) if skin else (m.picture("T_Noise", "Noise", m.around(2.7), "MASKS"), "RGB")
    # Glass on anything the size of a building: some rooms have their lights on at night.
    rooms = """
float3 cell = floor(WPos / float3(420.0, 420.0, 390.0));
float h = frac(sin(dot(cell, float3(12.9898, 78.233, 37.719))) * 43758.5453), h2 = frac(h * 57.31);
Emit += lerp(float3(1.0, 0.66, 0.36), float3(0.82, 0.92, 1.0), step(0.7, h2)) * step(0.66, h) * step(abs(VN.z), 0.6) * step(2500.0, Big) * Night * Glow * (0.12 + 0.34 * h2);""" if lit else ""
    more = dict(WPos=m.node("WorldPosition"), VN=m.node("VertexNormalWS"), Big=m.node("ObjectRadius")) if lit else {}
    e = m.code("float3 base = " + ("max(VC, 0.0)" if skin else "pow(max(VC, 0.0001), 2.2)") + """ * Tint * (1.0 + (Nz.r - 0.5) * Grain);
AO = lerp(1.0, VA, AOAmount);
Rough = saturate(lerp(R + (Nz.g - 0.5) * Grain * 0.6, R * 0.5, Wet * 0.6));
Emit = base * Emission * lerp(1.0, 0.12 + Night * 0.88, NightOnly) * Glow;""" + rooms + """
return base * lerp(1.0, 0.55 + 0.45 * VA, AOAmount) * lerp(1.0, 0.8, Wet * 0.5);
""", F3, dict(VC=vc, VA=(vc, "A"), Tint=m.colour("Tint", 1, 1, 1), Nz=nz, Grain=m.scalar("Grain", 0.16), R=m.scalar("Roughness", 0.65), AOAmount=m.scalar("AO", 1.0), Emission=m.scalar("Emission", 0.0), NightOnly=m.scalar("NightOnly", 0.0), Wet=m.dial("Wet"), Night=m.dial("Night"), Glow=m.dial("Glow"), **more),
               [("Rough", F1), ("AO", F1), ("Emit", F3)])
    m.out(e, P.MP_BASE_COLOR)
    m.out((e, "Rough"), P.MP_ROUGHNESS)
    m.out((e, "AO"), P.MP_AMBIENT_OCCLUSION)
    m.out((e, "Emit"), P.MP_EMISSIVE_COLOR)
    m.out(m.scalar("Metallic", 0.0), P.MP_METALLIC)
    m.out(m.scalar("Specular", 0.5), P.MP_SPECULAR)
    if lift:
        raise_with_distance(m)
    return m.done()


def raise_with_distance(m):
    """Float road paint a little higher the further away it is (less than a pixel), so the simplified ground never hides it."""
    far = m.node("Distance")
    m.wire(m.node("CameraPositionWS"), far, "A")
    m.wire(m.node("WorldPosition"), far, "B")
    m.out(m.code("return float3(0, 0, min(max(D - 6000.0, 0.0) * 0.00075, 260.0));", F3, dict(D=far)), P.MP_WORLD_POSITION_OFFSET)


paint = vertex_colour("M_Paint", NANITE)
panes = vertex_colour("M_PaintGlass", NANITE, lit=True)
marking = vertex_colour("M_Marking", NANITE, lift=True)
people = vertex_colour("M_People", dict(used_with_skeletal_mesh=True, used_with_morph_targets=True, two_sided=True), skin=True)

# ------------------------------------------------------------------ roof tiles and solar panels
m = Mat("M_RoofTile", **NANITE)
uv0, vc = m.node("TextureCoordinate"), m.node("VertexColor")
e = m.code("""
float2 q = UV * float2(7.0, 6.0);
q.x += 0.5 * fmod(floor(q.y), 2.0);
float2 f = frac(q);
float edge = smoothstep(0.0, 0.16, f.y);
float ridge = sin(f.x * 3.14159);
float each = frac(sin(dot(floor(q), float2(41.3, 289.1))) * 43758.5);
N = normalize(float3(cos(f.x * 3.14159) * 0.55, (0.35 - f.y) * 0.5, 1.0));
float far = saturate(length(ddx(q)) * 1.6);
N = normalize(lerp(N, float3(0, 0, 1), far));
return pow(max(VC, 0.0001), 2.2) * lerp((0.62 + 0.38 * edge) * (0.78 + 0.22 * ridge) * (0.88 + 0.24 * each), 0.8, far) * lerp(1.0, 0.75, Wet);
""", F3, dict(UV=uv0, VC=vc, Wet=m.dial("Wet")), [("N", F3)])
m.out(e, P.MP_BASE_COLOR)
m.out((e, "N"), P.MP_NORMAL)
m.out(m.scalar("Roughness", 0.75), P.MP_ROUGHNESS)
rooftile = m.done()

m = Mat("M_Solar", **NANITE)
uv0 = m.node("TextureCoordinate")
e = m.code("""
float2 f = frac(UV * float2(2.0, 2.0));
float2 g = frac(UV * float2(12.0, 20.0));
float frame = step(min(min(f.x, 1 - f.x) * 1.1, min(f.y, 1 - f.y) * 1.1), 0.035);
float wire = step(min(g.x, g.y), 0.07) * 0.35;
Rough = lerp(0.12, 0.5, frame);
return lerp(float3(0.012, 0.022, 0.055) + wire * 0.05, float3(0.5, 0.52, 0.54), frame);
""", F3, dict(UV=uv0), [("Rough", F1)])
m.out(e, P.MP_BASE_COLOR)
m.out((e, "Rough"), P.MP_ROUGHNESS)
solar = m.done()

# ------------------------------------------------------------------ water
m = Mat("M_Water", **NANITE)
time = m.node("Time")


def drift(metres, sx, sy):
    w = m.world(metres)
    return m.code("return UV + T * float2(SX, SY);", F2, dict(UV=w, T=time, SX=m.node("Constant", r=sx), SY=m.node("Constant", r=sy)))


n1, n2, n3 = m.picture("T_Waves_N", "Waves", drift(9.0, 0.021, 0.013), "NORMAL"), m.picture("T_Waves_N", "Waves", drift(27.0, -0.009, 0.011), "NORMAL"), m.picture("T_Waves_N", "Waves", drift(170.0, 0.0016, -0.0021), "NORMAL")
vc = m.node("VertexColor")
cam = m.node("CameraPositionWS")
wp = m.node("WorldPosition")
dist = m.node("Distance")
m.wire(cam, dist, "A")
m.wire(wp, dist, "B")
far = m.node("Divide", const_b=90000.0)
m.wire(dist, far, "A")
e = m.code("""
float f = saturate(Far);
float2 n = (A.xy * 0.55 + B.xy * 0.6) * (1.0 - f * 0.85) + C.xy * 0.5;
N = normalize(float3(n * Chop, 1.0));
Rough = lerp(0.045, 0.16, f);
return Deep * lerp(float3(1, 1, 1), pow(max(VC, 0.001), 2.2) * 2.2, UseVertex) * (0.85 + 0.3 * C.x);
""", F3, dict(A=(n1, "RGB"), B=(n2, "RGB"), C=(n3, "RGB"), Far=far, Chop=m.scalar("Chop", 0.42), Deep=m.colour("Deep", 0.013, 0.082, 0.088), VC=vc, UseVertex=m.scalar("UseVertex", 0.0)), [("N", F3), ("Rough", F1)])
m.out(e, P.MP_BASE_COLOR)
m.out((e, "N"), P.MP_NORMAL)
m.out((e, "Rough"), P.MP_ROUGHNESS)
m.out(m.scalar("Specular", 0.45), P.MP_SPECULAR)
water = m.done()

# ------------------------------------------------------------------ leaves
m = Mat("M_Leaf", two_sided=True, blend_mode=unreal.BlendMode.BLEND_MASKED, shading_model=unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE, **NANITE)
vc = m.node("VertexColor")
rnd = m.node("PerInstanceRandom")
nz = m.picture("T_Noise", "Noise", m.around(1.9), "MASKS")
wp = m.node("WorldPosition")
off = m.code("""
float t = T * (0.9 + 0.5 * R);
float2 p = WP.xy * 0.0021 + R * 17.0;
float gust = 0.55 + 0.45 * sin(T * 0.37 + WP.x * 0.0004);
float3 o = float3(sin(t * 1.7 + p.x) + 0.45 * sin(t * 4.1 + p.y * 3.0), cos(t * 1.4 + p.y) + 0.45 * sin(t * 3.6 + p.x * 3.0), 0.35 * sin(t * 2.6 + p.x * 2.0));
return o * VA * VA * Wind * gust * 14.0;
""", F3, dict(T=m.node("Time"), R=rnd, WP=wp, VA=(vc, "A"), Wind=m.dial("Wind")))
# While the camera follows the bus, leaves near the line between them fade out, so a tree never hides it.
eye, way = m.node("CameraPositionWS"), m.dial("Way")
rel, to, goal = m.node("Subtract"), m.node("Subtract"), m.node("ComponentMask", r=True, g=True, b=True, a=False)
gap = m.node("ComponentMask", r=False, g=False, b=False, a=True)
m.wire(way, goal, "")
m.wire(way, gap, "")
m.wire(wp, rel, "A")
m.wire(eye, rel, "B")
m.wire(goal, to, "A")
m.wire(eye, to, "B")
fade = m.code("""
if (Open < 1.0) return 1.0;
float k = saturate(dot(Rel, To) / max(dot(To, To), 1.0));
float keep = smoothstep(Open * 0.55, Open, length(Rel - To * k));
float2 px = Parameters.SvPosition.xy + 5.588238 * float(View.StateFrameIndexMod8);
return keep > frac(52.9829189 * frac(dot(px, float2(0.06711056, 0.00583715)))) ? 1.0 : 0.0;
""", F1, dict(Rel=rel, To=to, Open=gap))
mask = m.node("ShadowReplace")
m.wire(fade, mask, "Default")
m.wire(m.node("Constant", r=1.0), mask, "Shadow")
m.out(mask, P.MP_OPACITY_MASK)
e = m.code("""
float3 base = pow(max(VC, 0.0001), 2.2) * Shade;
base *= lerp(float3(1.12, 1.0, 0.72), float3(0.80, 1.0, 1.02), R) * (0.82 + 0.36 * frac(R * 7.31));
base *= 0.72 + 0.56 * Nz.r;
SSS = base * float3(0.42, 0.46, 0.14);
return base;
""", F3, dict(VC=vc, R=rnd, Nz=(nz, "RGB"), Shade=m.colour("Shade", 0.50, 0.46, 0.40)), [("SSS", F3)])
m.out(e, P.MP_BASE_COLOR)
m.out((e, "SSS"), P.MP_SUBSURFACE_COLOR)
m.out(m.scalar("Roughness", 0.72), P.MP_ROUGHNESS)
m.out(m.scalar("Specular", 0.25), P.MP_SPECULAR)
m.out(off, P.MP_WORLD_POSITION_OFFSET)
leaf = m.done()

# ------------------------------------------------------------------ clear glass, block numbers, screens
m = Mat("M_GlassClear", blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING, used_with_instanced_static_meshes=True)
f = m.node("Fresnel", exponent=3.0, base_reflect_fraction=0.06)
o = m.code("return lerp(Clear, 0.85, saturate(F));", F1, dict(F=f, Clear=m.scalar("Opacity", 0.16)))
m.out(m.colour("Tint", 0.20, 0.32, 0.34), P.MP_BASE_COLOR)
m.out(m.scalar("Roughness", 0.04), P.MP_ROUGHNESS)
m.out(o, P.MP_OPACITY)
clear = m.done()

m = Mat("M_Number", blend_mode=unreal.BlendMode.BLEND_MASKED, **NANITE)
vc = m.node("VertexColor")
t = m.picture("T_Number", "Letters", m.node("TextureCoordinate"), "ALPHA")
e = m.code("return pow(max(VC, 0.0001), 2.2);", F3, dict(VC=vc))
m.out(e, P.MP_BASE_COLOR)
m.out((t, "A"), P.MP_OPACITY_MASK)
m.out(m.scalar("Roughness", 0.8), P.MP_ROUGHNESS)
number = m.done()

m = Mat("M_Screen", used_with_nanite=True)
t = m.node("TextureSampleParameter2D", parameter_name="Screen", texture=lib.load_asset("/Engine/EngineResources/WhiteSquareTexture"))
m.wire(m.node("TextureCoordinate"), t, "UVs")
e = m.code("return S * Tint * Bright;", F3, dict(S=(t, "RGB"), Tint=m.colour("Tint", 0.95, 0.75, 0.30), Bright=m.scalar("Brightness", 1.2)))
m.out(m.node("Constant3Vector", constant=unreal.LinearColor(0.01, 0.01, 0.012, 1)), P.MP_BASE_COLOR)
m.out(e, P.MP_EMISSIVE_COLOR)
m.out(m.scalar("Roughness", 0.15), P.MP_ROUGHNESS)
screen = m.done()

# A soft ring or beacon for places the player can go.
m = Mat("M_Beacon", blend_mode=unreal.BlendMode.BLEND_ADDITIVE, shading_model=unreal.MaterialShadingModel.MSM_UNLIT, two_sided=True)
uv = m.node("TextureCoordinate")
e = m.code("""
float up = saturate(1.0 - UV.y);
float band = 0.55 + 0.45 * sin((UV.y * 9.0 + T * 2.2) * 3.14159);
return Tint * pow(up, 1.8) * band * Power;
""", F3, dict(UV=uv, T=m.node("Time"), Tint=m.colour("Tint", 1.0, 0.62, 0.12), Power=m.scalar("Power", 2.4)))
m.out(e, P.MP_EMISSIVE_COLOR)
beacon = m.done()

# ------------------------------------------------------------------ the named instances that meshes ask for
city = "/Game/Materials/City/MI_"
SIZES = dict(HDB_Win=(3.3, 2.8), HDB_Cor=(3.3, 2.8), HDB_End=(3.3, 2.8), Condo=(3.6, 3.1), House=(3.2, 3.2), Shophouse=(2.4, 3.8), Shopfront=(3.6, 3.6), Office=(3.0, 4.0), Mall=(4.0, 4.6),
             Industrial=(5.0, 5.0), School=(3.4, 3.6), Public=(4.0, 4.0), Generic=(3.4, 3.3), Carpark=(5.0, 2.9), VoidDeck=(4.0, 3.6))  # as in tools/osm/facades.py
for w, (bay, floor) in SIZES.items():
    instance(city + w, facade, {"Lights": dict(Office=0.26, Mall=0.35, Shopfront=0.75, VoidDeck=0.5, School=0.25, Public=0.35, Carpark=0.5).get(w, 0.42), "BayWidth": bay, "FloorHeight": floor, "PerFloor": 1.0 if w in ("Office", "Public", "Industrial") else 0.0, "Wash": 0.95 if w in ("Office", "Shopfront", "Shophouse") else 0.80},
             {"Colour": f"T_{w}_C", "Mask": f"T_{w}_M", "Normal": f"T_{w}_N"})
instance(city + "Concrete", paint, {"Roughness": 0.82}, colours={"Tint": (0.78, 0.78, 0.78)})
instance(city + "Roof", paint, {"Roughness": 0.88, "Grain": 0.34}, colours={"Tint": (0.52, 0.525, 0.53)})
instance(city + "Court", paint, {"Roughness": 0.8, "Grain": 0.2})
instance(city + "Bank", paint, {"Roughness": 0.92, "Grain": 0.4})
instance(city + "Deck", paint, {"Roughness": 0.85, "Grain": 0.22}, colours={"Tint": (0.85, 0.85, 0.86)})
instance(city + "Track", paint, {"Roughness": 0.95, "Grain": 0.5}, colours={"Tint": (0.72, 0.68, 0.62)})
instance(city + "Mark", marking, {"Roughness": 0.6, "Grain": 0.3, "AO": 0.0}, colours={"Tint": (0.80, 0.80, 0.80)})
instance(city + "Metal", paint, {"Roughness": 0.38, "Metallic": 0.9})
instance(city + "Tile", rooftile)
instance(city + "Solar", solar)
instance(city + "Lake", water, {"Chop": 0.22}, colours={"Deep": (0.020, 0.075, 0.066)})
instance(city + "Pool", water, {"Chop": 0.16, "UseVertex": 1.0}, colours={"Deep": (0.20, 0.42, 0.44)})
instance(city + "Sea", water)
instance(city + "Number", number)

kit = "/Game/Materials/Kit/MI_"
instance(kit + "LL_Paint", paint, {"Roughness": 0.66})
instance(kit + "LL_Gloss", paint, {"Roughness": 0.20, "Grain": 0.04, "Specular": 0.6})
instance(kit + "LL_Metal", paint, {"Roughness": 0.34, "Metallic": 0.95, "Grain": 0.08})
instance(kit + "LL_Glass", panes, {"Roughness": 0.06, "Grain": 0.0, "Specular": 0.9, "AO": 0.4})
instance(kit + "LL_Emit", paint, {"Emission": 1.4, "NightOnly": 0.75, "AO": 0.0})
instance(kit + "LL_Skin", people, {"Roughness": 0.52, "AO": 0.65})
instance(kit + "LL_Cloth", paint, {"Roughness": 0.86, "Grain": 0.12})
instance(kit + "LL_ClothSkinned", people, {"Roughness": 0.86, "AO": 0.8})
instance(kit + "LL_Hair", people, {"Roughness": 0.46, "AO": 0.8})
instance(kit + "LL_Eye", people, {"Roughness": 0.05, "Specular": 0.9, "AO": 0.0})
instance(kit + "LL_PaintSkinned", people, {"Roughness": 0.6, "AO": 0.8})
instance(kit + "LL_GlossSkinned", people, {"Roughness": 0.2, "Specular": 0.6, "AO": 0.7})
instance(kit + "LL_MetalSkinned", people, {"Roughness": 0.32, "Metallic": 0.95})
instance(kit + "LL_EmitSkinned", people, {"Emission": 1.6, "AO": 0.0})
instance(kit + "LL_Leaf", leaf)
instance(kit + "LL_GlassClear", clear)
instance(kit + "LL_Screen", screen)
instance(kit + "LL_Water", water, {"Chop": 0.3}, colours={"Deep": (0.05, 0.22, 0.25)})
unreal.log("LL materials finished")
