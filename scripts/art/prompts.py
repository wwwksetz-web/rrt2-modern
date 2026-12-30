"""Write docs/art-prompts.md: one complete image prompt per building."""
from pathlib import Path

T = """Create a sprite sheet showing one single {short} from four sides for a realistic railway strategy game. Arrange the four views in two columns and two rows, with wide empty space around each one, all at exactly the same scale.

In every view it is the same {long}. The {short} is turned by exactly 90 degrees from one view to the next, always seen corner-on so that two sides are visible.

The camera is a telephoto lens looking down from 30 degrees above the horizon, identical in all four views, with parallel lines staying parallel. Warm late-afternoon sunlight comes from the upper right of the picture in every view. Ultra-detailed, photorealistic rendering with crisp {detail}. The {short} stands alone as an isolated cut-out object that ends cleanly at {base}."""
WALL = "the foot of its walls"
YARD = "the straight edges of its rectangular yard"
R = [
("Round 1: these change the game most", [
("housb", "farmhouse", "1870s American wooden house: butter-yellow clapboard walls, white trim, a brown shingle gable roof, a covered front porch along the whole front and one brick chimney", "boards, shingles and window glass", WALL),
("housd", "villa", "large 1880s Victorian wooden villa of two and a half storeys: butter-yellow clapboard walls, white trim, crossing brown shingle gables, a bay window, a small corner porch and two brick chimneys", "boards, shingles and carved trim", WALL),
("th1ab", "pair of town houses", "block of two joined four-storey 1880s town houses: one in ochre stucco and one in brown brick, tall arched sash windows, stone doorsteps, heavy cornices and flat tar roofs with small chimneys and a skylight", "bricks, stone trim and window glass", WALL),
("ret1b", "shop building", "long two-storey 1890s brick shop building: red brick, large shop windows with wooden frames, blue-and-cream striped awnings along the front, tall upper windows, a stone cornice and a flat dark roof", "bricks, awnings and shop glass", WALL),
("com2b", "office building", "stepped 1900s city office building in tan brick: a wide two-storey base, a four-storey middle and a small six-storey corner tower, arched windows, stone bands and flat dark roofs with vents", "bricks, stone trim and window glass", WALL),
("textl", "textile mill", "large L-shaped four-storey 1880s textile mill: deep red brick piers with big multi-pane windows glowing warm from the workshops inside, a flat dark roof and a round wooden water tank on tall iron legs on the roof", "bricks, window panes and iron", WALL),
("steel", "steel mill", "huge 1890s steelworks: a towering black iron blast furnace with a skip hoist, four tall cylindrical hot-blast stoves, thick curved gas pipes, a slim chimney and a long grey corrugated casting hall, with a faint orange glow at the furnace foot", "rivets, pipes, ladders and rusty plate", WALL),
("meatp", "meat packing plant", "1890s meat packing plant: a long four-storey red brick hall with rows of windows, a flat dark roof with a black water tank on it, a tall round brick chimney, a lower brick engine house and a covered wooden loading platform along the front", "bricks, planks and window glass", WALL),
("cmine", "coal mine", "1880s coal mine: a tall black timber headframe with large iron winding wheels on top, a timber coal-sorting shed beneath it, and a small brick engine house with a grey shingle roof and a tall brick chimney", "timber beams, cables and spoked wheels", WALL),
("lumbr", "sawmill", "1870s sawmill: a long dark timber mill hall with a taller square loft in the middle, open working bays with a glimpse of saw benches, shingle roofs, and neat stacks of fresh pale planks standing beside the walls", "timber, shingles and stacked planks", "the foot of its walls and plank stacks"),
("grain", "grain elevator", "1880s prairie grain elevator: a tall narrow barn-red wooden tower with a small gabled cupola, a lower barn-red side shed, grey metal roofs and a long low barn-red storage barn beside it", "painted boards and metal roofing", WALL),
("cattl", "cattle yard", "1880s stockyard: a rectangular yard of packed brown earth divided into pens by weathered wooden fences, about forty brown and white cattle standing in the pens, water troughs, a timber loading ramp and a long low open shed with a shingle roof", "fence rails, hides and planks", YARD),
]),
("Round 2: the rest of the early industries", [
("housc", "cottage", "small 1860s wooden cottage of one and a half storeys: butter-yellow clapboard walls, white trim, green shutters, a brown shingle gable roof and one brick chimney", "boards, shingles and window glass", WALL),
("housg", "stone house", "small 1850s two-storey stone house: warm grey fieldstone walls, white window frames, a dark red door, a slate gable roof and two end chimneys", "stones, slates and window glass", WALL),
("th3ab", "pair of tenement houses", "block of two joined four-storey 1890s brick tenement houses: one in red-brown brick and one in cream brick, tall sash windows with stone lintels, iron fire stairs at the back and flat tar roofs with chimneys", "bricks, ironwork and window glass", WALL),
("ret3a", "warehouse", "long two-storey 1880s red brick warehouse: large green wooden loading doors, a loading platform, small arched windows, a stone cornice and a flat grey roof", "bricks, planks and iron hinges", WALL),
("com1a", "department store", "wide three-storey 1890s department store in tan brick: tall arched windows, large display windows on the ground floor, a higher corner section, carved stone bands and a flat dark roof with skylights", "bricks, carved stone and glass", WALL),
("dfarm", "dairy farm", "1870s dairy farm: a white wooden cow barn with a grey shingle roof, two round pale silos under one small roof beside it, a covered veranda and wooden steps", "white boards, shingles and silo hoops", WALL),
("sheep", "sheep farm", "1870s sheep farm: a rectangular grassy yard with weathered wooden pens holding about thirty white sheep, a grey stone and timber shearing barn with a steep shingle roof and a small metal wind pump", "wool, fence rails and stones", YARD),
("loggi", "logging camp", "1870s logging camp: a rectangular clearing with five dark log cabins with shingle roofs, large stacks of freshly cut pine logs, a timber loading crane and a low tool shed", "bark, log ends and shingles", "the straight edges of its rectangular clearing"),
("baker", "bakery", "1890s bakery: an ochre-plastered long hall with a red tile roof, two lower wings with grey metal roofs, a tall slim brick chimney and wide doors with bread crates beside them", "tiles, plaster and bricks", WALL),
("paper", "paper mill", "1880s paper mill: a cream-painted brick building of four storeys with tall arched windows, a stepped flat dark roof, a tall pale chimney and a timber loading platform along the front", "bricks, windows and planks", WALL),
("toold", "tool factory", "1880s tool and die works: a compact two-storey red-brown brick workshop with large arched windows, a low curved metal roof with skylights, brick corner piers and a small chimney", "bricks, iron window frames and roof metal", WALL),
("imine", "iron ore mine", "1870s iron ore mine: a rust-red timber headframe with a spoked winding wheel, a sloping covered conveyor, a red-brown timber processing shed and a small miners' house with a rusty metal roof", "timber, cables and rusty metal", WALL),
("cottn", "cotton gin house", "1860s cotton gin house: a long weathered wooden building with a corrugated metal roof, a taller square loft at one end, an open veranda, and white cotton bales piled by the door", "boards, roofing and cotton", WALL),
("dproc", "creamery", "1890s creamery: long white-plastered buildings of two storeys with dark grey slate roofs, a row of round roof vents, a lower side wing and a slim square chimney", "plaster, slates and window glass", WALL),
("caner", "cannery", "1890s cannery: a white wooden hall of two storeys with a dark shingle roof, a round wooden water tank on a timber frame on the roof, and a loading platform stacked with crates", "boards, shingles and crates", WALL),
("port_", "harbour pier", "1880s harbour pier: a square timber deck on tall wooden piles, a dark stone and timber customs shed with a red roof in the middle, two wooden cargo cranes, ropes, barrels and crates", "planks, ropes and barrels", "the feet of its wooden piles"),
("prodc", "orchard farm", "1880s fruit farm: two small golden-brown timber packing sheds with shingle roofs and stacks of wooden crates full of red apples and oranges", "boards, shingles and fruit", WALL),
("distl", "distillery", "1890s distillery: a four-storey red brick still house with arched windows, a very tall round brick chimney, three round wooden vats on a side roof, copper pipes and a slate-roofed cask store", "bricks, copper and wood staves", WALL),
]),
("Round 3: later and rarer industries", [
("auto_", "car factory", "1920s car factory: a very long pale concrete and brick hall with a raised glazed roof monitor along its length, big steel-framed windows and small roof vents", "concrete, glazing bars and vents", WALL),
("oilrf", "oil refinery", "1930s oil refinery: a tall slim steel distillation column with platforms and a small flame at the top, a dense maze of silver pipes on racks, a tall thin chimney and one big round cream storage tank", "pipes, ladders and riveted plate", WALL),
("oilwl", "oil derrick", "1900s oil well: a tall tapering timber derrick with cross-bracing, a big wooden walking beam with a bull wheel and a small plank engine shed at its foot", "timber braces and cables", WALL),
("elect", "electricity works", "1910s electric power station yard: a rectangular fenced gravel yard with rows of grey transformers, brown porcelain insulators, tall steel lattice gantries and a small brick control house", "insulators, wires and steel lattice", YARD),
("chem_", "chemical plant", "1930s chemical works: round cream and copper-coloured tanks, silver spherical tanks, long pipe bridges on steel racks and two small brick process houses on a concrete floor", "pipes, valves and tanks", YARD),
("cemnt", "cement works", "1920s cement works: four tall round grey concrete silos, a high square elevator tower, a white processing house on columns and a low red brick office", "concrete, dust and steel stairs", WALL),
("gravl", "gravel works", "1900s gravel works: weathered grey timber crushing towers on stilts with two sloping chutes, standing on one low mound of loose grey gravel", "timber, gravel and chutes", "the foot of its gravel mound"),
("tiref", "tyre factory", "1920s tyre factory: a long red brick hall with a grey roof full of angled skylights, tall white-framed windows and brick corner piers, with stacks of black tyres by the door", "bricks, skylights and rubber", WALL),
("fertl", "fertiliser plant", "1920s fertiliser plant: broad low grey concrete buildings with flat sandy roofs, a taller central block, roof vents and a round steel ball tank on legs", "concrete, vents and steel", WALL),
("alum_", "aluminium works", "1930s aluminium works: a tall blue-painted corrugated steel hall on short steel columns, with a long roof ridge vent and streaks of weathering", "corrugated steel and weathering", WALL),
("baux_", "bauxite mine", "1930s bauxite mine tower: a tall blue-green steel ore tower with cream walkways on every level, a cream roof, a lower side shed and a sloping stair", "steel plate, railings and ore dust", WALL),
("uran_", "uranium mine", "1950s uranium mill: a chain of stepped pale-grey corrugated buildings, climbing from a low front shed to a tall rear tower, with small windows and covered conveyors", "corrugated metal and windows", WALL),
("nuker", "nuclear power station", "1970s nuclear power station: three wide concave concrete cooling towers with thin white steam, a domed reactor building and a long dark turbine hall", "concrete, steam and steel", WALL),
("coffe", "coffee farm", "1880s coffee farm: a dark timber drying shed with a broad shingle roof and a veranda, and a raised platform with red-brown coffee beans drying in the sun", "boards, shingles and beans", WALL),
("sugar", "sugar farm", "1880s sugar farm: a long golden-brown timber shed with a shingle roof and an iron stove pipe, bundles of green-gold sugar cane stacked against the wall", "boards, shingles and cane", WALL),
("rubbr", "rubber farm", "1900s rubber farm: a small golden-brown timber hut on short stilts with a palm-thatched roof, and pale rubber sheets hanging on a rack", "thatch, bamboo and rubber sheets", WALL),
]),
]
o = ["# Prompts for the building artwork", "",
"Settings in AI Studio for every picture: shape 1:1, size 2K, PNG with a transparent background.", "",
"If the four views differ from each other, answer with:", "",
"```", "Keep the top-left building exactly as it is. Redraw the other three so they are clearly the same building with the same roof, walls and details, each turned a further 90 degrees. Keep everything else unchanged.", "```", ""]
n = 0
for title, items in R:
    o += [f"## {title}", ""]
    for stem, short, long, detail, base in items:
        n += 1
        o += [f"### {n}. {short[0].upper() + short[1:]} (`{stem}`)", "", "```", T.format(short=short, long=long, detail=detail, base=base), "```", ""]
Path(__file__).resolve().parents[2].joinpath("docs/art-prompts.md").write_text("\n".join(o), encoding="utf8", newline="\n")
print(n)

M = """

## Train materials

Settings: shape 1:1, size 2K. These are plain square pictures without transparency.

"""
MATERIALS = [
("boards", "painted wooden boards", "painted wooden siding that will be repeated across the sides of railway coaches and goods wagons", "Vertical tongue-and-groove boards fill the frame edge to edge, exactly 16 boards of equal width across, all painted the same light neutral grey. The paint is slightly worn: fine cracks, faint brush marks, a little dust in the narrow grooves and a few small chips where pale wood shows. The wear is spread evenly, with no single area drawing the eye."),
("plate", "riveted steel plate", "painted riveted steel plate that will be repeated across locomotive tenders, tanks and steel wagons", "Flat steel sheets fill the frame edge to edge in a regular grid, exactly 4 sheets across and 4 sheets down, joined by narrow seams with one straight row of small round rivet heads along both sides of every seam. Everything is painted the same light neutral grey, with fine scratches, light dust and faint rust stains below some of the rivets. The wear is spread evenly, with no single area drawing the eye."),
("soot", "sooty boiler metal", "blackened locomotive boiler metal that will be repeated across boilers, frames and carriage roofs", "Smooth heavy sheet iron fills the frame edge to edge in dark charcoal grey, showing about two metres of surface. It is covered with a thin uneven film of soot and oil: soft cloudy patches, fine vertical water streaks, tiny pits and small brushed scratches in slightly lighter grey. The marks are spread evenly, with no single area drawing the eye."),
("timber", "raw sawn timber", "rough sawn timber that will be repeated across flat wagon floors, crates and stacks of lumber", "Unpainted sawn planks fill the frame edge to edge, exactly 12 planks of equal width across, running from top to bottom. The wood is a warm pale brown pine with clear grain, saw marks, small knots, nail heads and narrow dark gaps between the planks, a little weathered to grey. The knots are spread evenly, with no single area drawing the eye."),
("coal", "heaped coal", "loose lump coal that will be repeated across the loads of tenders and coal wagons", "Loose lumps of black coal fill the frame edge to edge, showing about two metres of surface, with lumps from the size of an egg to the size of a fist lying in every direction. The broken faces are glossy blue-black and dark grey, with fine coal dust in the gaps. The lumps are spread evenly, with no single area drawing the eye."),
]
out = Path(__file__).resolve().parents[2] / "docs/art-prompts.md"
text = out.read_text(encoding="utf8") + M
for i, (name, title, use, look) in enumerate(MATERIALS, n + 1):
    text += f"### {i}. {title.capitalize()} (`{name}`)\n\n```\nCreate a tileable base-colour texture for a 3D game: {use}. The game adds its own light and reflections, so the image records only the true colours of the surface. Capture it like a flat copy-stand scan, with the camera pointing straight down and soft, even, overcast-style light.\n\n{look} The pattern continues off every edge, so the picture repeats seamlessly side by side and top to bottom.\n```\n\n"
out.write_text(text, encoding="utf8", newline="\n")
