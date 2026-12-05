local PLANET_CONFIGS = {
vulcanus = {
radius = 12,
ocean = { "lava-hot", "lava", "water" },
ground = { "volcanic-ash-flats", "volcanic-ash-dark", "volcanic-soil-dark", "dirt-1" }
},
fulgora = {
radius = 10,
ocean = { "oil-ocean-deep", "oil-ocean-shallow", "water" },
ground = { "fulgoran-dust", "fulgoran-sand", "fulgoran-rock", "dirt-1" }
},
gleba = {
radius = 10,
ocean = { "wetland-light-green-slime", "wetland-yumako", "water" },
ground = { "natural-yumako-soil", "lowland-brown-blubber", "grass-1" },
split_ground = { "natural-jellynut-soil", "lowland-cream-red", "grass-1" }
},
aquilo = {
radius = 9,
ocean = { "ammoniacal-ocean", "ammoniacal-ocean-2", "water" },
ground = { "snow-flat", "snow-crests", "ice-smooth", "dirt-1" }
}
}

local function pick_valid_tile(candidates)
if not candidates then return nil end
for _, name in ipairs(candidates) do
if prototypes.tile[name] then
return name
end
end
return "dirt-1"
end

local function set_void_map_gen(surface, ocean_tile)
local mgs = surface.map_gen_settings
mgs.autoplace_controls = {}
mgs.autoplace_settings = {
tile = { settings = { [ocean_tile] = {} } },
entity = { settings = {} },
decorative = { settings = {} }
}
surface.map_gen_settings = mgs
end

local function paint_chunk_island(surface, area, cfg)
local ocean_tile = pick_valid_tile(cfg.ocean)
local ground_tile = pick_valid_tile(cfg.ground)
local split_tile = pick_valid_tile(cfg.split_ground)
local radius = cfg.radius

local tiles = {}
local left = math.floor(area.left_top.x)
local top = math.floor(area.left_top.y)
local right = math.ceil(area.right_bottom.x) - 1
local bottom = math.ceil(area.right_bottom.y) - 1

for x = left, right do
for y = top, bottom do
local dist = math.max(math.abs(x), math.abs(y))
local tile = ocean_tile
if dist <= radius then
if split_tile and x > 0 then
tile = split_tile
else
tile = ground_tile
end
end
table.insert(tiles, { name = tile, position = { x, y } })
end
end
-- Pass false for correct_tiles: faster and avoids unnecessary edge-transition overhead
surface.set_tiles(tiles, false)

for _, entity in ipairs(surface.find_entities(area)) do
if entity.valid and entity.type ~= "character" and entity.force.name ~= "player" then
entity.destroy()
end
end
end

local function repaint_existing_chunks(surface, cfg)
for chunk in surface.get_chunks() do
local area = {
left_top = { x = chunk.x * 32, y = chunk.y * 32 },
right_bottom = { x = (chunk.x + 1) * 32, y = (chunk.y + 1) * 32 }
}
paint_chunk_island(surface, area, cfg)
end
end

local function build_island_now(surface, cfg)
local area = {
left_top = { x = -64, y = -64 },
right_bottom = { x = 64, y = 64 }
}
paint_chunk_island(surface, area, cfg)
end

local function spawn_patch(surface, resource_name, cx, cy, size, amount)
if not prototypes.entity[resource_name] then return end
for x = cx - size, cx + size do
for y = cy - size, cy + size do
if (x - cx)^2 + (y - cy)^2 <= size^2 then
surface.create_entity({
name = resource_name,
position = { x + 0.5, y + 0.5 },
amount = amount
})
end
end
end
end

local function fill_chest(surface, position, items)
local chest = surface.create_entity({ name = "steel-chest", position = position, force = "player" })
if not chest then return end
local inv = chest.get_inventory(defines.inventory.chest)
for _, item in ipairs(items) do
if prototypes.item[item.name] then
inv.insert(item)
end
end
end

local function setup_vulcanus()
storage.ready = storage.ready or {}
local vulcanus = game.surfaces["vulcanus"]
if storage.ready.vulcanus and vulcanus then
return vulcanus
end

vulcanus = vulcanus or game.planets["vulcanus"].create_surface()
local cfg = PLANET_CONFIGS.vulcanus

set_void_map_gen(vulcanus, pick_valid_tile(cfg.ocean))
storage.ready.vulcanus = true
repaint_existing_chunks(vulcanus, cfg)
build_island_now(vulcanus, cfg)

-- Starter patches calibrated for ~30x safety margin to reach orbit
vulcanus.create_entity({ name = "sulfuric-acid-geyser", position = { -8.5, -8.5 }, amount = 300000 })
spawn_patch(vulcanus, "calcite", -6, 6, 2, 350)        -- 13 * 350 = 4,550 calcite
spawn_patch(vulcanus, "coal", 6, -6, 2, 600)          -- 13 * 600 = 7,800 coal
spawn_patch(vulcanus, "tungsten-ore", 6, 6, 2, 400)   -- 13 * 400 = 5,200 tungsten

-- Harvestable Big Volcanic Rocks for manual starter stone/coal/tungsten
local rock_positions = { { -3.5, -9.5 }, { 2.5, -9.5 }, { -9.5, 2.5 } }
for _, pos in ipairs(rock_positions) do
if prototypes.entity["big-volcanic-rock"] then
vulcanus.create_entity({ name = "big-volcanic-rock", position = pos })
end
end

-- 2 Foundries keeps early recipe-switching puzzle engaging without tedious soft-locks
fill_chest(vulcanus, { 0.5, -2.5 }, {
{ name = "offshore-pump", count = 2 },
{ name = "foundry", count = 2 },
{ name = "pumpjack", count = 2 },
{ name = "big-mining-drill", count = 1 },
{ name = "electric-mining-drill", count = 4 },
{ name = "chemical-plant", count = 2 },
{ name = "assembling-machine-1", count = 2 },
{ name = "solar-panel", count = 8 },
{ name = "medium-electric-pole", count = 12 },
{ name = "pipe", count = 100 },
{ name = "pipe-to-ground", count = 12 },
{ name = "transport-belt", count = 100 },
{ name = "inserter", count = 20 },
{ name = "stone", count = 50 },
{ name = "iron-plate", count = 50 },
{ name = "copper-plate", count = 50 },
{ name = "calcite", count = 100 }
})

return vulcanus
end

local function setup_other_planet(surface)
storage.ready = storage.ready or {}
local name = surface.name
if storage.ready[name] then return end

local cfg = PLANET_CONFIGS[name]
if not cfg then return end

set_void_map_gen(surface, pick_valid_tile(cfg.ocean))
storage.ready[name] = true
repaint_existing_chunks(surface, cfg)
build_island_now(surface, cfg)

if name == "fulgora" then
-- 29 * 1,000,000 = 29M scrap so Holmium is never permanently capped
spawn_patch(surface, "scrap", 4, 4, 3, 1000000)
fill_chest(surface, { 0.5, -2.5 }, {
{ name = "recycler", count = 2 },
{ name = "lightning-rod", count = 2 },
{ name = "accumulator", count = 4 }
})

elseif name == "gleba" then
if prototypes.entity["yumako-tree"] then
surface.create_entity({ name = "yumako-tree", position = { -4.5, -4.5 } })
end
if prototypes.entity["jellystem"] then
surface.create_entity({ name = "jellystem", position = { 4.5, 4.5 } })
end
-- Includes pentapod-egg + bioflux so egg cloning & Agricultural Science are possible without wild rafts
fill_chest(surface, { 0.5, -2.5 }, {
{ name = "yumako-seed", count = 10 },
{ name = "jellynut-seed", count = 10 },
{ name = "yumako", count = 10 },
{ name = "jellynut", count = 10 },
{ name = "bioflux", count = 20 },
{ name = "pentapod-egg", count = 5 },
{ name = "biochamber", count = 1 }
})

elseif name == "aquilo" then
if prototypes.entity["lithium-brine"] then
surface.create_entity({ name = "lithium-brine", position = { -4.5, -4.5 }, amount = 300000 })
end
if prototypes.entity["fluorine-vent"] then
surface.create_entity({ name = "fluorine-vent", position = { 4.5, 4.5 }, amount = 300000 })
end
fill_chest(surface, { 0.5, -2.5 }, {
{ name = "heating-tower", count = 2 },
{ name = "heat-pipe", count = 20 },
{ name = "offshore-pump", count = 1 },
{ name = "chemical-plant", count = 1 },
{ name = "solar-panel", count = 4 },
{ name = "solid-fuel", count = 50 }
})
end
end

local function move_player_to_vulcanus(player_index)
local player = game.get_player(player_index)
if not player then return end

local vulcanus = setup_vulcanus()

if player.surface.name ~= "vulcanus" then
player.teleport({ 0.5, 0.5 }, vulcanus)
end

storage.players_initialized = storage.players_initialized or {}
if not storage.players_initialized[player.index] then
player.clear_items_inside()
storage.players_initialized[player.index] = true
end
end

script.on_init(function()
storage.ready = {}

if remote.interfaces["freeplay"] then
if remote.interfaces["freeplay"]["set_disable_crashsite"] then
remote.call("freeplay", "set_disable_crashsite", true)
end
if remote.interfaces["freeplay"]["set_skip_intro"] then
remote.call("freeplay", "set_skip_intro", true)
end
end

local force = game.forces["player"]
local starter_techs = {
"planet-discovery-vulcanus",
"foundry",
"calcite-processing",
"landfill"
}
for _, tech in ipairs(starter_techs) do
if force.technologies[tech] then
force.technologies[tech].researched = true
end
end

setup_vulcanus()
end)

script.on_event(defines.events.on_player_created, function(event)
move_player_to_vulcanus(event.player_index)
end)

script.on_event(defines.events.on_cutscene_cancelled, function(event)
move_player_to_vulcanus(event.player_index)
end)

script.on_event(defines.events.on_surface_created, function(event)
local surface = game.get_surface(event.surface_index)
if surface and surface.name ~= "vulcanus" then
setup_other_planet(surface)
end
end)

script.on_event(defines.events.on_chunk_generated, function(event)
local surface = event.surface
local name = surface.name
storage.ready = storage.ready or {}

-- Wait until initial surface setup finishes so chunk painting never races with entity placement
if not storage.ready[name] then return end

local cfg = PLANET_CONFIGS[name]
if cfg then
paint_chunk_island(surface, event.area, cfg)
end
end)