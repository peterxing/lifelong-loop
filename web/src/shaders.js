// All the light in the game: one small set of lighting functions, shared by every material.
// The looks of walls, windows, ground, water, leaves and clouds are ported from tools/unreal/materials.py.
import * as THREE from 'three';

const v3 = (x = 0, y = 0, z = 0) => ({ value: new THREE.Vector3(x, y, z) }), num = (v = 0) => ({ value: v });

/** Values every material reads. Sky, shadows and lamps keep them up to date. */
export const U = {
  uTime: num(), uNight: num(), uDusk: num(), uWet: num(), uWind: num(0.55), uCover: num(0.16), uGlow: num(1),
  uEye: v3(), uSun: v3(0.3, 0.8, 0.2), uSunCol: v3(3, 2.9, 2.7), uMoonCol: v3(),
  uZenith: v3(0.2, 0.4, 0.8), uHorizon: v3(0.6, 0.75, 0.9), uWarm: v3(), uHalo: v3(), uAmbUp: v3(0.6, 0.7, 0.9), uAmbDown: v3(0.25, 0.24, 0.2),
  uFog: { value: new THREE.Vector4(0.0001, 0.008, 40, 0.94) },
  uNearMap: { value: null }, uFarMap: { value: null }, uNearMat: { value: new THREE.Matrix4() }, uFarMat: { value: new THREE.Matrix4() }, uShade: { value: new THREE.Vector2(1, 1) },
  uLampAt: { value: Array.from({ length: 8 }, () => new THREE.Vector4(0, 0, 0, 1)) }, uLampCol: { value: Array.from({ length: 8 }, () => new THREE.Vector3()) }, uLamps: num(0),
  uNoise: { value: null }, uDetail: { value: null }, uWaves: { value: null }, uClouds: { value: null },
  uWay: { value: new THREE.Vector4(0, 0, 0, 0) }, uGain: { value: null },
};

const SHARED = /* glsl */`
precision highp sampler2DShadow;
precision highp sampler2DArray;
uniform float uTime, uNight, uDusk, uWet, uCover, uGlow;
uniform vec3 uEye, uSun, uSunCol, uMoonCol, uZenith, uHorizon, uWarm, uHalo, uAmbUp, uAmbDown;
uniform vec4 uFog;
uniform sampler2D uNoise;
#define sat(x) clamp(x, 0.0, 1.0)
vec3 lin(vec3 c) { return pow(max(c, 0.0001), vec3(2.2)); }
float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }

/** The clear sky in any direction. Fog, glass and water use it too, so everything belongs to the same day. */
vec3 skyAt(vec3 d) {
	float up = max(d.y, 0.0), s = max(dot(d, uSun), 0.0);
	vec2 h = normalize(d.xz + 1e-5), t = normalize(uSun.xz + 1e-5);
	vec3 low = mix(uHorizon, uWarm, pow(sat(dot(h, t) * 0.5 + 0.5), 3.0) * step(0.0001, dot(uWarm, uWarm)));
	vec3 c = mix(low, uZenith, pow(up, 0.52));
	return c + uHalo * (pow(s, 7.0) * 0.30 + pow(s, 60.0) * 0.55);
}

vec3 haze(vec3 col, vec3 rel) {
	float dist = length(rel);
	if (dist < uFog.z) return col;
	vec3 d = rel / max(dist, 0.001);
	float dy = rel.y * uFog.y;
	float thin = exp(-max(uEye.y, 0.0) * uFog.y) * (abs(dy) > 0.001 ? (1.0 - exp(-dy)) / dy : 1.0);
	float f = min(1.0 - exp(-max(dist - uFog.z, 0.0) * uFog.x * thin), uFog.w);
	return mix(col, skyAt(normalize(vec3(d.x, max(d.y, 0.015), d.z))), f);
}
`;

const SHADOWS = /* glsl */`
uniform sampler2DShadow uNearMap, uFarMap;
uniform mat4 uNearMat, uFarMat;
uniform vec2 uShade;

float tap(sampler2DShadow map, vec3 q, float px) {
#ifdef FINE
	float s = 0.0;
	for (int x = -1; x <= 1; x++) for (int y = -1; y <= 1; y++) s += texture(map, vec3(q.xy + vec2(x, y) * px * 1.15, q.z));
	return s / 9.0;
#else
	return (texture(map, vec3(q.xy + vec2(-0.6, -0.25) * px, q.z)) + texture(map, vec3(q.xy + vec2(0.25, -0.6) * px, q.z)) + texture(map, vec3(q.xy + vec2(0.6, 0.25) * px, q.z)) + texture(map, vec3(q.xy + vec2(-0.25, 0.6) * px, q.z))) * 0.25;
#endif
}

/** How much sun reaches a spot: a sharp map close by, a coarse one further out (only looked up where the sharp one ends), and none beyond. */
float sunlit(vec3 rel, vec3 n) {
	float slope = 1.0 - sat(dot(n, uSun)), s = 1.0, sharp = 0.0;
	if (uShade.x > 0.0) {
		vec3 q = (uNearMat * vec4(rel + n * (0.03 + 0.09 * slope), 1.0)).xyz;
		vec2 e = abs(q.xy - 0.5);
		sharp = smoothstep(0.5, 0.43, max(e.x, e.y)) * step(q.z, 1.0);
		if (sharp > 0.0) s = tap(uNearMap, q, uShade.x);
	}
	if (sharp < 1.0 && uShade.y > 0.0) {
		vec3 q = (uFarMat * vec4(rel + n * (0.35 + 0.7 * slope), 1.0)).xyz;
		vec2 e = abs(q.xy - 0.5);
		float edge = smoothstep(0.5, 0.42, max(e.x, e.y)) * step(q.z, 1.0);
		s = mix(edge > 0.0 ? mix(1.0, tap(uFarMap, q, uShade.y), edge) : 1.0, s, sharp);
	}
	return s;
}
`;

const LIGHT = SHADOWS + /* glsl */`
uniform vec4 uLampAt[8];
uniform vec3 uLampCol[8];
uniform int uLamps;

vec3 mirror(vec3 r, float rough) {
	vec3 soft = mix(uAmbDown, uAmbUp, r.y * 0.5 + 0.5);
	float blur = smoothstep(0.10, 0.70, rough);
	if (blur >= 1.0) return soft;  // most of the city is this rough, and there's no point working out the sky for it
	vec3 sky = skyAt(normalize(vec3(r.x, abs(r.y) + 0.02, r.z)));
	return mix(mix(uAmbDown * 0.9, sky, smoothstep(-0.12, 0.10, r.y)), soft, blur);
}

/** Sun, sky, bounced light, reflections and lamps on one spot. f0 is how much it mirrors head-on. */
vec3 shine(vec3 base, vec3 n, vec3 rel, float rough, float f0, float metal, float ao, float wrap) {
	vec3 v = -normalize(rel);
	float nv = abs(dot(n, v)) + 0.0001, nl = dot(n, uSun), day = 0.0;
	vec3 body = base * (1.0 - metal), spec = mix(vec3(f0), base, metal), col = vec3(0.0);
	float lit = sat((nl + wrap) / (1.0 + wrap));
	if (lit > 0.0 && uSunCol.r > 0.001) {
		day = sunlit(rel, n) * mix(0.72 + 0.28 * ao, 1.0, sat(nl));
		vec3 h = normalize(uSun + v);
		float nh = sat(dot(n, h)), a = max(rough * rough, 0.004), q = nh * nh * (a * a - 1.0) + 1.0;
		float d = min(a * a / (3.14159 * q * q), 60.0);
		col += uSunCol * day * (body * lit + spec * d * (rough * 0.25 + 0.25) * sat(nl));
	}
	col += body * mix(uAmbDown, uAmbUp, n.y * 0.5 + 0.5) * ao;
	col += body * uMoonCol * sat(dot(n, vec3(0.42, 0.78, 0.46))) * ao;
	vec4 r = rough * vec4(-1.0, -0.0275, -0.572, 0.022) + vec4(1.0, 0.0425, 1.04, -0.04);
	float k = min(r.x * r.x, exp2(-9.28 * nv)) * r.x + r.y;
	vec2 ab = vec2(-1.04, 1.04) * k + r.zw;
	col += mirror(reflect(-v, n), rough) * (spec * ab.x + ab.y * sat(f0 * 25.0)) * mix(ao, 1.0, 0.3);
	for (int i = 0; i < uLamps; i++) {
		vec3 to = uLampAt[i].xyz - rel;
		float reach = uLampAt[i].w, d2 = dot(to, to);
		if (d2 < reach * reach) {
			float far = sqrt(d2), x = far / reach, fall = (1.0 - x * x) * (1.0 - x * x) / (1.0 + d2 * 0.22);
			vec3 l = to / max(far, 0.01);
			col += uLampCol[i] * fall * (body * sat((dot(n, l) + 0.25) / 1.25) + spec * pow(sat(dot(n, normalize(l + v))), 24.0 / (rough + 0.05)) * (1.0 - rough)) * mix(ao, 1.0, 0.4);
		}
	}
	return col;
}

vec3 grit(vec3 n, float metres) {
	vec3 w = (uEye + vR) / metres;
	vec2 q = abs(n.y) > 0.5 ? w.xz : abs(n.x) > abs(n.z) ? w.zy : w.xy;
	return texture2D(uNoise, q).rgb;
}
`;

const FINISH = /* glsl */`
	gl_FragColor = vec4(haze(col, vR), alpha);
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
`;

const VERTEX = /* glsl */`
#include <common>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
varying vec3 vR, vN, vO;
varying vec4 vC;
VARY
void main() {
	#include <morphinstance_vertex>
	#include <beginnormal_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	vO = transformed;
	#if defined(USE_COLOR_ALPHA)
	vC = color;
	#elif defined(USE_COLOR)
	vC = vec4(color, 1.0);
	#else
	vC = vec4(1.0);
	#endif
	BEFORE
	#ifdef USE_INSTANCING
		transformed = (instanceMatrix * vec4(transformed, 1.0)).xyz;
		objectNormal = mat3(instanceMatrix) * objectNormal;
	#endif
	AFTER
	vec4 seen = modelViewMatrix * vec4(transformed, 1.0);
	vR = (vec4(seen.xyz, 0.0) * viewMatrix).xyz;
	vN = mat3(modelMatrix) * objectNormal;
	gl_Position = projectionMatrix * seen;
	LAST
}`;

const HEAD = /* glsl */`
varying vec3 vR, vN, vO;
varying vec4 vC;
` + SHARED;

// ------------------------------------------------------------------ buildings
const CITY = HEAD + LIGHT + /* glsl */`
varying vec2 vU;
varying vec4 vK;
uniform sampler2DArray uWalls, uMasks;
const vec2 SIZE[15] = vec2[15](vec2(3.3, 2.8), vec2(3.3, 2.8), vec2(3.3, 2.8), vec2(3.6, 3.1), vec2(3.2, 3.2), vec2(2.4, 3.8), vec2(3.0, 4.0), vec2(4.0, 4.6), vec2(5.0, 5.0), vec2(3.4, 3.6), vec2(4.0, 4.0), vec2(3.4, 3.3), vec2(5.0, 2.9), vec2(3.6, 3.6), vec2(4.0, 3.6));
const float LIGHTS[15] = float[15](0.42, 0.42, 0.42, 0.42, 0.42, 0.42, 0.26, 0.35, 0.42, 0.25, 0.35, 0.42, 0.5, 0.75, 0.5);

void main() {
	float alpha = 1.0;
	vec3 n = normalize(vN), col, paint = lin(vC.rgb);
	int k = int(vK.x * 255.0 + 0.5);
	vec4 tex = texture(uWalls, vec3(vU, float(min(k, 14))));
	vec3 mask = texture(uMasks, vec3(vU, float(min(k, 14)))).rgb;
	if (k < 15) {
		bool byFloor = k == 6 || k == 8 || k == 10;
		float seed = vK.y * 255.0, wash = k == 5 || k == 6 || k == 13 ? 0.95 : 0.80;
		vec3 base = tex.rgb * mix(vec3(1.0), paint, mask.r) * wash;
		float rough = mix(mask.b, mask.b * 0.55, uWet * 0.7), glass = smoothstep(0.80, 0.94, mask.g), ao = vC.a;
		vec2 g = vU * 4.0, cell = floor(g + 0.0005) + floor(seed * 3.83);
		float h = hash(cell), h2 = fract(h * 57.31), h3 = fract(h * 173.7), row = fract(sin(cell.y * 91.17 + seed * 1.22) * 4375.85);
		float on = byFloor ? step(0.34, row) * step(0.12, h) : step(0.52, h);
		vec3 warm = mix(vec3(1.0, 0.66, 0.36), vec3(0.82, 0.92, 1.0), max(step(0.80, h2), byFloor ? 0.6 : 0.0));
		vec3 glow = vec3(0.0);
		float litUp = on * uNight * LIGHTS[k] * uGlow * (0.55 + 0.75 * h2);
		if (glass > 0.01) {
			// A room behind every pane: follow the line of sight into a box and see what it hits.
			vec3 r = normalize(vR), across = normalize(vec3(n.z, 0.0, -n.x));
			vec3 d = vec3(dot(r, across) / SIZE[k].x, -r.y / SIZE[k].y, max(-dot(r, n), 0.06) / 4.2), p = vec3(fract(g), 0.0), inv = 1.0 / (abs(d) + 0.0001);
			float tx = (d.x > 0.0 ? 1.0 - p.x : p.x) * inv.x, ty = (d.y > 0.0 ? 1.0 - p.y : p.y) * inv.y, tz = inv.z, t = min(tx, min(ty, tz));
			vec3 q = p + d * t, wall = mix(vec3(0.74, 0.67, 0.56), mix(vec3(0.52, 0.64, 0.66), vec3(0.76, 0.55, 0.45), step(0.5, h3)), step(0.40, h2)), room = wall * 0.72;
			if (tz <= t) {
				room = mix(wall, vec3(0.30, 0.19, 0.12), step(0.56, q.y) * step(abs(q.x - 0.25 - 0.5 * h3), 0.21));
				room = mix(room, mix(vec3(0.75, 0.30, 0.22), vec3(0.20, 0.42, 0.46), step(0.5, h)), step(abs(q.x - 0.3 - 0.4 * h2), 0.13) * step(abs(q.y - 0.34), 0.09));
			} else if (ty <= t) room = d.y > 0.0 ? vec3(0.36, 0.25, 0.16) : vec3(0.80, 0.77, 0.70) + 0.9 * step(length(q.xz - vec2(0.5, 0.45)), 0.14) * on * uNight;
			room *= 1.0 - 0.6 * sat(q.z);
			room = mix(room, wall * 0.55, sat(length(fwidth(g)) * 1.6 - 0.15));
			glow = glass * room * (warm * litUp * 2.6 + (uAmbUp * 0.62 + uSunCol * 0.03 + 0.01) * (1.0 - uNight));
			base = mix(base, base * 0.24, glass);
		}
		glow += (1.0 - glass) * mask.g * (0.15 + tex.rgb) * warm * litUp * 1.5;
		col = shine(base * mix(0.66, 1.0, ao) * mix(1.0, 0.82, uWet * (1.0 - mask.g) * 0.6), 		n, vR, mix(rough, min(rough, 0.12), glass), mix(0.03, 0.26, glass), 0.0, ao, 0.0) + glow;
	} else {
		float rough = 0.82, grain = 0.16, metal = 0.0;
		vec3 tint = vec3(0.78);
		if (k == 17) { rough = 0.88; grain = 0.34; tint = vec3(0.52, 0.525, 0.53); }
		else if (k == 18) {
			vec2 q = vU * vec2(7.0, 6.0);
			q.x += 0.5 * mod(floor(q.y), 2.0);
			vec2 f = fract(q);
			float far = sat(length(fwidth(q)) * 1.2);
			tint = vec3(mix((0.62 + 0.38 * smoothstep(0.0, 0.16, f.y)) * (0.78 + 0.22 * sin(f.x * 3.14159)) * (0.88 + 0.24 * hash(floor(q))), 0.8, far));
			rough = 0.75; grain = 0.1;
		} else if (k == 19) { rough = 0.38; metal = 0.9; tint = vec3(1.0); }
		else if (k == 20) {
			vec2 f = fract(vU * 2.0);
			float frame = step(min(min(f.x, 1.0 - f.x) * 1.1, min(f.y, 1.0 - f.y) * 1.1), 0.035);
			paint = mix(vec3(0.012, 0.022, 0.055), vec3(0.5, 0.52, 0.54), frame); tint = vec3(1.0); rough = mix(0.14, 0.5, frame); grain = 0.0;
		} else if (k == 21) { rough = 0.85; grain = 0.22; tint = vec3(0.85, 0.85, 0.86); }
		else if (k == 22) { rough = 0.95; grain = 0.5; tint = vec3(0.72, 0.68, 0.62); }
		else if (k == 23) { rough = 0.6; grain = 0.3; tint = vec3(0.8); }
		vec3 nz = grit(n, 2.7), base = paint * tint * (1.0 + (nz.r - 0.5) * grain);
		col = shine(base * (0.55 + 0.45 * vC.a) * mix(1.0, 0.8, uWet * 0.5), n, vR, sat(mix(rough + (nz.g - 0.5) * grain * 0.6, rough * 0.5, uWet * 0.6)), 0.04, metal, vC.a, 0.0);
	}
` + FINISH + '}';

// ------------------------------------------------------------------ the ground, near and far
const GROUND = HEAD + LIGHT + /* glsl */`
uniform sampler2D uDetail;
#ifdef PICTURE
uniform sampler2D uPic;
varying vec2 vU;
#endif
#ifdef FAR
uniform sampler2D uHere;
#endif

void main() {
	float alpha = 1.0;
	vec3 n = normalize(vN), w = uEye + vR, nz = texture2D(uNoise, w.xz / 61.0).rgb;
	float dist = length(vR), near = sat(1.4 - dist / 160.0);
#ifdef PICTURE
	#ifdef FAR
	// The streets themselves are there. The far ground reaches a few metres in underneath, so no sky shows at the join.
	vec2 o = vec2(9.0 / 56000.0, 9.0 / 34000.0), p = o * vec2(1.0, -1.0);
	if (min(min(texture2D(uHere, vU + o).r, texture2D(uHere, vU - o).r), min(texture2D(uHere, vU + p).r, texture2D(uHere, vU - p).r)) > 0.5) discard;
	#endif
	vec4 pic = texture2D(uPic, vU);
	#ifdef HOLES
	if (pic.a < 0.5) discard;
	#endif
	vec3 c = lin(pic.rgb), d1 = texture2D(uDetail, w.xz / 4.0).rgb;
	float green = smoothstep(-0.01, 0.05, c.g - max(c.r, c.b));
	vec3 base = c * mix(vec3(0.84, 0.82, 0.78), vec3(0.54, 0.53, 0.44), green);
	base = mix(vec3(dot(base, vec3(0.3, 0.6, 0.1))), base, 0.88) * mix(1.0, (0.62 + 0.76 * d1.r), near) * (0.86 + 0.28 * nz.g);
	float rough = 0.92, ao = 1.0, hard = 0.0;
#else
	int k = int(vC.a * 255.0 / 16.0 + 0.5);
	vec3 base, d2 = texture2D(uDetail, w.xz / 3.2).rgb, d3 = texture2D(uDetail, w.xz / 6.5).rgb;
	float rough = 0.80, ao = 1.0, hard = 1.0;
	if (k == 1) base = vec3(0.115, 0.116, 0.124) * mix(1.0, 0.72 + 0.56 * d3.b, near) * (0.86 + 0.28 * nz.r);
	else if (k == 2) { base = vec3(0.40, 0.365, 0.305) * mix(1.0, 0.55 + 0.9 * d2.g, near) * (0.9 + 0.2 * nz.g); hard = 0.6; }
	else if (k == 3) base = vec3(0.33, 0.115, 0.07) * (0.75 + 0.5 * d3.b);
	else if (k == 4) base = vec3(0.68, 0.66, 0.60) * (0.8 + 0.4 * d3.b);
	else if (k == 5) base = vec3(0.74, 0.42, 0.03) * (0.8 + 0.4 * d3.b);
	else if (k == 7 || k == 8) base = vec3(0.47, 0.45, 0.41) * (0.8 + 0.4 * d3.b) * (k == 8 ? 0.7 : 1.0);
	else if (k == 9) { base = vec3(0.035, 0.045, 0.040); rough = 0.10; }
	else if (k == 10) { base = lin(vC.rgb) * (0.80 + 0.34 * d2.g) * (0.92 + 0.16 * nz.r); hard = 0.8; }
	else base = lin(vC.rgb) * (0.86 + 0.28 * d2.g) * 0.9;
#endif
	float puddle = sat((nz.b - 0.52) * 7.0) * uWet * hard;
	rough = mix(rough, mix(0.42, 0.06, puddle), uWet * hard);
	base *= mix(1.0, 0.55, uWet * hard);
	vec3 col = shine(base, n, vR, rough, 0.035, 0.0, ao, 0.0);
#ifndef PICTURE
	if (k == 10) {  // an airport's aprons, under their floodlights
		float pool = texture2D(uNoise, w.xz / 420.0).r;
		col += base * vec3(1.0, 0.80, 0.55) * max(uNight, uDusk * 0.5) * uGlow * (0.05 + 0.20 * smoothstep(0.35, 0.70, pool));
	}
#endif
#ifdef FAR
	if (pic.a < 0.5) {
		vec3 v = -normalize(vR);
		float fres = 0.02 + 0.74 * pow(1.0 - sat(v.y), 5.0);
		col = vec3(0.012, 0.070, 0.074) * (uAmbUp * 1.2 + uSunCol * 0.5 * sat(uSun.y)) * (1.0 - fres) + skyAt(reflect(-v, vec3(0.0, 1.0, 0.0))) * fres;
		col += uSunCol * pow(sat(dot(vec3(0.0, 1.0, 0.0), normalize(uSun + v))), 90.0) * 0.55;
	}
#endif
` + FINISH + '}';

const WATER = HEAD + LIGHT + /* glsl */`
uniform sampler2D uWaves;
#ifdef PICTURE
uniform sampler2D uPic;
varying vec2 vU;
#endif
void main() {
	float alpha = 1.0;
	vec3 w = uEye + vR;
	float dist = length(vR), far = sat(dist / 900.0);
#ifdef PICTURE
	float land = smoothstep(0.42, 0.62, texture2D(uPic, vU).a);
#else
	float land = 0.0;
#endif
	vec2 a = texture2D(uWaves, w.xz / 9.0 + uTime * vec2(0.021, 0.013)).xy - 0.5, b = texture2D(uWaves, w.xz / 27.0 + uTime * vec2(-0.009, 0.011)).xy - 0.5, c = texture2D(uWaves, w.xz / 170.0 + uTime * vec2(0.0016, -0.0021)).xy - 0.5;
	vec2 q = ((a * 1.1 + b * 1.2) * (1.0 - far * 0.85) + c) * 0.30;
	vec3 n = normalize(vec3(q.x, 1.0, q.y)), v = -normalize(vR), deep = vec3(0.012, 0.070, 0.074) * (0.85 + 0.6 * c.x);
	n = normalize(mix(n, vec3(0.0, 1.0, 0.0), sat(dist / 4000.0)));
	float fres = 0.02 + 0.98 * pow(1.0 - sat(dot(n, v)), 5.0) * 0.75;
	vec3 r = reflect(-v, n);
	r.y = abs(r.y);
	vec3 col = deep * (uAmbUp * 1.2 + uSunCol * 0.5 * sat(uSun.y)) * (1.0 - fres) + skyAt(r) * fres;
	vec3 h = normalize(uSun + v);
	col += uSunCol * pow(sat(dot(n, h)), mix(520.0, 90.0, far)) * (0.9 - 0.5 * far) * 1.4;
	for (int i = 0; i < uLamps; i++) {
		vec3 to = uLampAt[i].xyz - vR;
		col += uLampCol[i] * pow(sat(dot(n, normalize(normalize(to) + v))), 200.0) * 0.4 / (1.0 + dot(to, to) * 0.004);
	}
	// Under the edge of the land the bank shows, so from across the water it reads as a wall.
	col = mix(col, vec3(0.30, 0.27, 0.22) * (uAmbUp * 0.7 + uSunCol * 0.18), land);
` + FINISH + '}';

// ------------------------------------------------------------------ people, buses, furniture, landmarks
const MODEL = HEAD + LIGHT + /* glsl */`
varying vec4 vS;
uniform vec3 uTint;
uniform float uLit;
#ifdef TINTED
varying vec3 vPaintA, vPaintB;
varying float vFore;
#endif
void main() {
	float alpha = 1.0;
	vec3 n = normalize(vN);
	#ifdef DOUBLE_SIDED
	n *= gl_FrontFacing ? 1.0 : -1.0;
	#endif
	float rough = vS.x, metal = vS.y, type = floor(vS.w * 8.0 + 0.5), ao = type == 5.0 ? 1.0 : mix(1.0, vC.a, type == 3.0 ? 0.4 : type == 4.0 ? 0.75 : 1.0), grain = type == 0.0 ? 0.16 : 0.03, wrap = type == 4.0 ? 0.18 : 0.0;
	vec3 base = lin(vC.rgb) * uTint, glow = vec3(0.0);
	#ifdef TINTED
	// an airline's own two colours, over the ones the model came with
	base = mix(mix(base, lin(vPaintA), step(abs(vS.z - 0.4), 0.05)), lin(vPaintB), step(abs(vS.z - 0.7), 0.05));
	#endif
	if (type == 2.0) {
		// leaves
		base *= vec3(0.62, 0.60, 0.46) * (0.72 + 0.56 * grit(n, 1.9).r);
		wrap = 0.55; ao = 1.0;
	} else if (grain > 0.1) {
		vec3 nz = grit(n, 2.7);
		base *= 1.0 + (nz.r - 0.5) * grain;
		rough += (nz.g - 0.5) * grain * 0.6;
	}
	base *= mix(1.0, 0.55 + 0.45 * vC.a, type == 2.0 || type == 5.0 ? 0.0 : type == 4.0 ? 0.75 : 1.0);
	if (type == 5.0) glow = base * (1.4 * uGlow) * mix(1.0, 0.12 + uNight * 0.88, 0.75) * uLit;
	#ifdef ROOMS
	if (type == 3.0) {
		vec3 cell = floor((uEye + vR) / vec3(4.2, 3.9, 4.2));
		float h = fract(sin(dot(cell, vec3(12.9898, 78.233, 37.719))) * 43758.5453), h2 = fract(h * 57.31);
		glow += mix(vec3(1.0, 0.66, 0.36), vec3(0.82, 0.92, 1.0), step(0.7, h2)) * step(0.66, h) * step(abs(n.y), 0.6) * uNight * uGlow * (0.12 + 0.34 * h2);
	}
	#endif
	#ifdef TINTED
	if (type == 3.0) glow += vec3(1.0, 0.84, 0.62) * max(uNight, uDusk * 0.7) * uGlow * (1.0 - smoothstep(0.2, 0.5, vFore)) * 0.55 * uLit;  // the cabin's lights are on, and the cockpit's are low
	#endif
	vec3 col = shine(base * mix(1.0, 0.85, uWet * 0.5), n, vR, clamp(mix(rough, rough * 0.6, uWet * 0.5), 0.05, 1.0), type == 3.0 ? 0.08 : type == 1.0 ? 0.055 : 0.04, metal, ao, wrap) + glow;
` + FINISH + '}';

const TREE = HEAD + LIGHT + /* glsl */`
varying float vRnd;
#ifdef WAY
uniform vec4 uWay;
#endif
void main() {
	float alpha = 1.0;
	#ifdef WAY
	// While the camera follows the bus, leaves near the line between them fade out, so a tree never hides it.
	// Only then: a shader that can throw pixels away is slower everywhere else.
	{
		float k = sat(dot(vR, uWay.xyz) / max(dot(uWay.xyz, uWay.xyz), 1.0)), keep = smoothstep(uWay.w * 0.55, uWay.w, length(vR - uWay.xyz * k));
		if (keep < fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))))) discard;
	}
	#endif
	vec3 n = normalize(vN) * (gl_FrontFacing ? 1.0 : -1.0), base = lin(vC.rgb);
	if (vRnd >= 0.0) {
		// The simple far crowns are smooth, so break them up into something leafier.
		vec3 w = uEye + vR, g1 = grit(vec3(0.0, 1.0, 0.0), 5.3), g2 = texture2D(uNoise, (abs(n.x) > abs(n.z) ? w.zy : w.xy) / 4.1).rgb;
		float leafy = g1.r * 0.6 + g2.g * 0.6, far = sat(length(vR) / 60.0 - 0.6);
		n = normalize(n + (vec3(g1.r, g2.r, g1.b) - 0.5) * 1.5 * far);
		base *= vec3(0.52, 0.45, 0.38) * mix(vec3(1.12, 1.0, 0.72), vec3(0.80, 1.0, 1.02), vRnd) * (0.82 + 0.36 * fract(vRnd * 7.31)) * mix(0.72 + 0.56 * grit(vec3(0.0, 1.0, 0.0), 1.9).r, 0.35 + 1.1 * leafy, far);
		vec3 v = -normalize(vR);
		float through = pow(sat(dot(-v, uSun) * 0.5 + 0.5), 3.0) * 0.5;
		n = normalize(n + vec3(0.0, 0.35, 0.0));
		vec3 col = shine(base, n, vR, 0.72, 0.02, 0.0, 0.62 + 0.38 * sat(vN.y * 0.5 + 0.5), 0.35) + base * vec3(1.0, 1.1, 0.35) * uSunCol * through * 0.35 * sunlit(vR, n)
			+ base * vec3(0.95, 1.1, 0.5) * (uAmbUp * 0.42 + uSunCol * 0.055);  // light that finds its way through the crown, so its underside isn't black
		gl_FragColor = vec4(haze(col, vR), 1.0);
	} else gl_FragColor = vec4(haze(shine(base * (0.55 + 0.45 * vC.a), n, vR, 0.85, 0.03, 0.0, vC.a, 0.0), vR), 1.0);
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
}`;

const GLASS = HEAD + LIGHT + /* glsl */`
uniform float uWithin;
void main() {
	vec3 n = normalize(vN), v = -normalize(vR);
	float f = pow(1.0 - abs(dot(n, v)), 3.0), alpha = mix(0.16, 0.80, f);
	vec3 col = mix(vec3(0.03, 0.05, 0.055) * (uAmbUp + uSunCol * 0.2), mirror(reflect(-v, n * (gl_FrontFacing ? 1.0 : -1.0)), 0.05), 0.35 + 0.6 * f);
	// the lights are on inside, seen from outside at night
	float lit = uWithin * uNight * uGlow;
	col = mix(col, vec3(1.0, 0.90, 0.72) * 0.95, 0.75 * lit);
	alpha = max(alpha, 0.52 * lit);
` + FINISH + '}';

const SCREEN = HEAD + /* glsl */`
uniform sampler2D uPic;
uniform float uPower;
varying vec2 vU;
void main() {
	float alpha = 1.0;
	vec3 col = texture2D(uPic, vU).rgb * uPower;
` + FINISH + '}';

const LETTERS = HEAD + LIGHT + /* glsl */`
uniform sampler2D uPic;
varying vec2 vU;
void main() {
	float alpha = 1.0;
	if (texture2D(uPic, vU).r < 0.5) discard;
	vec3 col = shine(lin(vC.rgb), normalize(vN), vR, 0.8, 0.04, 0.0, 1.0, 0.0);
` + FINISH + '}';

/** Towers on the horizon: plain boxes with rows of windows that light up at night. */
const BOX = HEAD + LIGHT + /* glsl */`
varying vec3 vTint, vSize;
void main() {
	float alpha = 1.0;
	vec3 n = normalize(vN), base = lin(vTint) * 0.8;
	float side = step(abs(n.y), 0.5);
	vec2 g = vec2(abs(vO.x) > 0.499 ? vO.z * vSize.z : vO.x * vSize.x, vO.y * vSize.y) / vec2(3.3, 2.9), cell = floor(g), f = fract(g);
	float blur = sat(length(fwidth(g)) * 1.3), pane = mix(step(0.18, f.x) * step(f.x, 0.82) * step(0.30, f.y) * step(f.y, 0.82), 0.33, blur) * side;
	base = mix(base, base * 0.42, pane * 0.8);
	float h = hash(cell + floor(vSize.xz * 7.0)), on = mix(step(0.6, h), 0.35, blur);
	vec3 col = shine(base * mix(0.75, 1.0, sat(vO.y * vSize.y / 30.0)), n, vR, 0.7, 0.04, 0.0, mix(0.6, 1.0, sat(vO.y * vSize.y / 30.0)), 0.0) + pane * on * max(uNight, uDusk * 0.6) * uGlow * mix(vec3(1.0, 0.66, 0.36), vec3(0.82, 0.92, 1.0), step(0.7, fract(h * 57.3))) * 0.34;
` + FINISH + '}';

const SKY = /* glsl */`
varying vec3 vR;
` + SHARED + /* glsl */`
uniform sampler2D uClouds;
float puff(vec2 q, vec2 w) { return texture2D(uClouds, q * 0.105 + w).r * 0.78 + texture2D(uClouds, q * 0.46 + w * 2.1).g * 0.32; }
void main() {
	vec3 v = normalize(vR);
	vec2 w = uTime * vec2(0.00085, 0.0003), p = v.xz / (max(v.y, 0.0) + 0.15);
	vec3 sky = skyAt(v), sunny = uSunCol * 0.34, dull = uAmbUp * 0.80;
	float high = texture2D(uClouds, p * vec2(0.045, 0.06) + w * 0.5).b;
	sky = mix(sky, sunny * 0.55 + dull * 1.1, high * 0.22 * (1.0 - uCover) * sat(v.y * 5.0));
	float disk = smoothstep(0.99985, 0.99994, dot(v, uSun)) * (1.0 - uCover);
	sky += uSunCol * disk * 6.0;
	float d = puff(p, w), edge = mix(0.675, 0.30, uCover), c = smoothstep(edge, edge + mix(0.13, 0.36, uCover), d);
	vec2 s = normalize(uSun.xz + 0.0001) * 0.22 * (1.15 - 0.6 * sat(uSun.y));
	float thick = smoothstep(edge, edge + 0.44, d), lit = sat(0.66 + (d - puff(p + s, w)) * 2.4 - thick * 0.34) * mix(1.0, 0.45, uCover);
	float ahead = pow(sat(dot(v, uSun)), 7.0) * (1.0 - thick) * (1.0 - uCover * 0.8);
	vec3 body = sunny * (lit * 0.95 + ahead * 1.5) + dull * (1.35 - 0.5 * thick) + uMoonCol * (0.5 + 0.6 * lit);
	c *= smoothstep(0.01, 0.15, v.y);
	vec3 col = mix(sky, body, c * 0.97), g = floor(v * 420.0);
	float h = fract(sin(dot(g, vec3(12.9898, 78.233, 37.719))) * 43758.5453);
	col += uNight * (1.0 - c) * step(0.99955, h) * smoothstep(0.10, 0.5, v.y) * 0.5;
	col += uNight * vec3(0.050, 0.034, 0.022) * pow(1.0 - sat(v.y), 7.0) * (1.0 + 1.2 * c);
	col += (hash(gl_FragCoord.xy) - 0.5) / 255.0;
	gl_FragColor = vec4(col, 1.0);
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
}`;

const vertex = ({ vary = '', before = '', after = '', last = '' } = {}) => VERTEX.replace('VARY', vary).replace('BEFORE', before).replace('AFTER', after).replace('LAST', last);

/** Tyre smoke: soft round puffs that always face you. Light goes right through them, so they're lit from every side. */
const SMOKE = /* glsl */`
varying vec3 vR, vK;
varying vec2 vQ;
` + SHARED + /* glsl */`
void main() {
	float n = texture2D(uNoise, vQ * 0.13 + vK.y).r, alpha = (1.0 - smoothstep(0.10, 1.0, length(vQ) + (n - 0.5) * 0.7)) * vK.x * smoothstep(0.0, 0.45, vK.z);
	if (alpha < 0.003) discard;
	vec3 col = 0.80 * (mix(uAmbDown, uAmbUp, 0.70) + uSunCol * 0.36 + uMoonCol * 0.7) + (uHalo + uWarm * 0.6) * 0.22 * pow(sat(dot(normalize(vR), uSun)), 3.0);
` + FINISH + '}';
const PUFF = /* glsl */`
attribute vec4 puff, look;
varying vec3 vR, vK;
varying vec2 vQ;
void main() {
	vec4 q = modelViewMatrix * vec4(puff.xyz, 1.0);
	float c = cos(look.y), s = sin(look.y);
	vQ = position.xy;
	q.xy += mat2(c, s, -s, c) * position.xy * puff.w;
	vR = q.xyz * mat3(viewMatrix);
	vK = vec3(look.x, look.z, vR.y + cameraPosition.y - look.w);
	gl_Position = projectionMatrix * q;
}`;

let fine = true;
const made = [];
/** Softer shadow edges cost more; small devices go without. */
export function setFine(on) {
  fine = on;
  for (const m of made) { if (on) m.defines.FINE = 1; else delete m.defines.FINE; m.needsUpdate = true; }
}

function material(fragment, { vertex: vs = vertex(), uniforms = {}, defines = {}, ...rest } = {}) {
  const m = new THREE.ShaderMaterial({ vertexShader: vs, fragmentShader: fragment, uniforms: { ...U, ...uniforms }, defines: { ...defines, ...(fine ? { FINE: 1 } : {}) }, vertexColors: true, ...rest });
  made.push(m);
  return m;
}
export const forget = (m) => { const i = made.indexOf(m); if (i >= 0) made.splice(i, 1); m.dispose(); };

const flatOn = { transparent: false, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1.5, polygonOffsetUnits: -60 };
export const make = {
  city: (walls, masks) => material(CITY, { vertex: vertex({ vary: 'attribute vec4 kind;\nvarying vec2 vU;\nvarying vec4 vK;', before: 'vU = uv; vK = kind;' }), uniforms: { uWalls: { value: walls }, uMasks: { value: masks } } }),
  terrain: (pic, holes) => material(GROUND, { vertex: vertex({ vary: 'varying vec2 vU;', before: 'vU = uv;' }), uniforms: { uPic: { value: pic } }, defines: { PICTURE: 1, ...(holes ? { HOLES: 1 } : {}) }, vertexColors: false }),
  island: (pic, here) => material(GROUND, { vertex: vertex({ vary: 'varying vec2 vU;', before: 'vU = uv;' }), uniforms: { uPic: { value: pic }, uHere: { value: here } }, defines: { PICTURE: 1, FAR: 1 }, vertexColors: false }),
  road: () => material(GROUND, flatOn),
  water: (pic) => material(WATER, { vertex: pic ? vertex({ vary: 'varying vec2 vU;', before: 'vU = uv;' }) : vertex(), uniforms: pic ? { uPic: { value: pic } } : {}, defines: pic ? { PICTURE: 1 } : {}, vertexColors: false }),
  model: ({ rooms = false, both = false, tint = [1, 1, 1] } = {}) => material(MODEL, { vertex: vertex({ vary: 'attribute vec4 surf;\nvarying vec4 vS;', before: 'vS = surf;' }), uniforms: { uTint: { value: new THREE.Vector3(...tint) }, uLit: num(1) }, defines: rooms ? { ROOMS: 1 } : {}, side: both ? THREE.DoubleSide : THREE.FrontSide }),
  /** A plane, in its airline's two colours. many: each copy brings its own (see Herd in airfield.js); if not, they're the same for everything drawn with this. */
  plane: ({ many = false, a = [1, 1, 1], b = [1, 1, 1] } = {}) => {
    const m = material(MODEL, {
      vertex: vertex({ vary: `attribute vec4 surf;\nvarying vec4 vS;\nvarying vec3 vPaintA, vPaintB;\nvarying float vFore;\n${many ? 'attribute vec3 tintA, tintB;' : 'uniform vec3 uPaintA, uPaintB;'}`, before: `vS = surf; vFore = abs(normal.z); vPaintA = ${many ? 'tintA' : 'uPaintA'}; vPaintB = ${many ? 'tintB' : 'uPaintB'};` }),
      uniforms: { uTint: v3(1, 1, 1), uLit: num(1), uPaintA: v3(...a), uPaintB: v3(...b) }, defines: { TINTED: 1 },
    });
    m.tinted = many;
    return m;
  },
  tree: () => material(TREE, {
    vertex: vertex({
      vary: 'attribute float leaf;\nvarying float vRnd;\nuniform float uTime, uWind;',
      after: `
	float rnd = fract(sin(dot(instanceMatrix[3].xz, vec2(12.9898, 78.233))) * 43758.5453);
	vRnd = leaf > 0.5 ? rnd : -1.0;
	#ifdef SWAY
	if (leaf > 0.5) {
		float t = uTime * (0.9 + 0.5 * rnd), a = color.a;
		vec2 p = transformed.xz * 0.21 + rnd * 17.0;
		transformed += vec3(sin(t * 1.7 + p.x) + 0.45 * sin(t * 4.1 + p.y * 3.0), 0.35 * sin(t * 2.6 + p.x * 2.0), cos(t * 1.4 + p.y) + 0.45 * sin(t * 3.6 + p.x * 3.0)) * a * a * uWind * 0.14;
	}
	#endif`,
    }), side: THREE.DoubleSide, defines: { SWAY: 1 },
  }),
  /** within: 1 for the windows of something with its lights on inside. */
  glass: (within = 0) => material(GLASS, { uniforms: { uWithin: num(within) }, transparent: true, depthWrite: false, side: THREE.DoubleSide }),
  /** Each copy of the square brings puff (where it is, and how big) and look (how thick, which way round, which bit of the noise, and how high the ground is). */
  smoke: () => material(SMOKE, { vertex: PUFF, transparent: true, depthWrite: false, side: THREE.DoubleSide, vertexColors: false }),
  screen: (pic, power = 1.2) => material(SCREEN, { vertex: vertex({ vary: 'varying vec2 vU;', before: 'vU = uv;' }), uniforms: { uPic: { value: pic }, uPower: num(power) } }),
  letters: (pic) => material(LETTERS, { vertex: vertex({ vary: 'varying vec2 vU;', before: 'vU = uv;' }), uniforms: { uPic: { value: pic } } }),
  box: () => material(BOX, { vertex: vertex({ vary: 'attribute vec3 tint;\nvarying vec3 vTint, vSize;', before: 'vTint = tint; vSize = vec3(length(instanceMatrix[0].xyz), length(instanceMatrix[1].xyz), length(instanceMatrix[2].xyz));', after: 'objectNormal = normalize(mat3(instanceMatrix) * normal);' }), vertexColors: false }),
  sky: () => {
    const m = material(SKY, { vertex: 'varying vec3 vR; void main() { vR = position; vec4 p = projectionMatrix * vec4(mat3(viewMatrix) * position, 1.0); gl_Position = p.xyww; }', side: THREE.BackSide, depthWrite: false, vertexColors: false });
    return m;
  },
};
