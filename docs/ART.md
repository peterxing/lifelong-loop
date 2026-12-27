# Art guide

Lifelong Loop looks like a finely made model of Singapore on a sunny day: true sizes and true places, simple shapes, rich light. Think of a museum diorama or a vinyl toy photographed at golden hour. It isn't photorealistic, and it isn't blocky.

## The look

- **Shapes first.** Every object must read from its silhouette alone. Round the edges that hands or eyes would meet (bevel 1 to 4 cm on furniture, 5 to 15 cm on vehicles). No razor-sharp cubes.
- **Three sizes of detail.** A big form, a few medium parts, then small touches only where people will stand close.
- **Colour does the work of texture.** There are no image textures. Vary colour gently: lighter tops, darker bases, a slightly different tone for each part. Nothing is pure black, pure white or fully saturated.
- **Warm light, cool shade.** Creams, terracotta and coral against deep tropical greens and sea blue.
- **Singapore, recognisably.** Rain trees, HDB void decks, covered walkways, bus stops with their yellow box, hawker tables, dragon playgrounds, uniforms, tudungs and turbans.
- **Kind.** People are drawn with affection and dignity, whatever their age, race, faith, body or ability. Children look like children: no make-up, no tight or revealing clothes, no adult poses.

## The rules every model follows

| | |
|---|---|
| Units | metres, Z up |
| Front | faces **-Y** in Blender |
| Origin | on the ground, at the centre of the footprint |
| Colour | in the colour attribute `Color`, set with `ll.paint` |
| Colour alpha | ambient occlusion from `ll.bake_ao` (1 = open). On `LL_Leaf` it is wind weight: 0 at the trunk, 1 at the tips |
| Materials | only the names in `ll.MATERIALS` |
| Export | `ll.export(object, category, "SM_Name")` writes `Art/<category>/SM_Name.glb` |
| Moving parts | exported as separate objects in the same file, each with its origin on its hinge or axle |

Landmarks are the one exception on direction: they are modelled in map metres (+X east, +Y north) and keep their true compass direction.

## Materials

| Name | Use it for |
|---|---|
| `LL_Paint` | walls, concrete, wood, stone, painted things |
| `LL_Gloss` | cars, buses, plastic toys, playgrounds, helmets |
| `LL_Metal` | bare metal: poles, rails, frames |
| `LL_Glass` | windows you don't see through (dark, reflective) |
| `LL_GlassClear` | windows you do see through |
| `LL_Leaf` | leaves and grass |
| `LL_Emit` | lamps, signs, lit screens |
| `LL_Screen` | flat screens that the game draws on: needs UVs 0 to 1 |
| `LL_Water` | small ponds and fountains |
| `LL_Skin`, `LL_Cloth`, `LL_Hair`, `LL_Eye` | people |

## Budgets (triangles)

Small props 100 to 1,500. Furniture and street furniture 300 to 4,000. Trees 1,500 to 9,000. Cars 3,000 to 8,000. The hero bus 25,000 to 60,000. Landmarks 5,000 to 150,000. People 6,000 to 12,000.

## Checking work

Render with `ll.preview(name)`, open the PNG and look at it properly, from at least two angles. Fix what looks wrong and render again. A model isn't finished until its picture would make someone smile and a Singaporean would recognise it.
