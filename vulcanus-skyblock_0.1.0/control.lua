-- Vulcanus Lava Skyblock (v0.2.0) - Complete, self-contained control.lua

local PLANETS = {
vulcanus = {
radius = 12, -- 25x25 solid volcanic ash square (-12..12)
land = "volcanic-ash-dark",
fallback_land = "dirt-1",
ocean = "lava-hot",
fallback_ocean = "water",
lock_radius = 32 -- protect central island from post-setup chunk painting
},
fulgora = {
radius = 10, -- 21x21 island (-10..10)
land = "fulgoran-rock",
fallback_land = "dirt-1",
ocean = "oil-ocean-deep",
fallback_ocean = "water",
lock_radius = 32
},
gleba = {
radius = 10, -- 21x21 split Yumako/Jellynut island (-10..10)
land = "natural-yumako-soil",
land_alt = "natural-jellynut-soil",
fallback_land = "grass-1",
ocean = "wetland-light-green-slime",
fallback_ocean = "water",
lock_radius = 32
},
aquilo = {
radius = 9, -- 19x19 island (-9..9)
land = "snow-flat",
fallback_land = "dirt-1",
ocean = "ammoniacal-ocean",
fallback_ocean = "water",
lock_radius = 32
}
}

-- Resolve a valid tile name safely against game.tile_prototypes
local function pick_valid_tile(preferred, fallback)
local protos = prototypes and prototypes.tile or game.tile_prototypes
if preferred and protos and protos[preferred] then
return preferred
end
if fallback and protos and protos[fallback] then
return fallback
end
return "grass-1"
end

-- Helper to check if an item prototype exists before inserting into chests
local function item_exists(name)
local protos = prototypes and prototypes.item or game.item_prototypes
return protos and protos[name] ~= nil
end

-- Helper to check if an entity prototype exists before spawning
local function entity_exists(name)
local protos = prototypes and prototypes.entity or game.entity_prototypes
return protos and protos[name] ~= nil
end

-- Paint an area into ocean + optional central island square
local function paint_area_island(surface, area, cfg, include_island, destroy_entities)
local land_tile = pick_valid_tile(cfg.land, cfg.fallback_land)
local land_alt_tile = cfg.land_alt and pick_valid_tile(cfg.land_alt, land_tile) or land_tile
local ocean_tile = pick_valid_tile(cfg.ocean, cfg.fallback_ocean)
local r = cfg.radius

local lt_x = area.left_top.x or area.left_top[1]
local lt_y = area.left_top.y or area.left_top[2]
local rb_x = area.right_bottom.x or area.right_bottom[1]
local rb_y = area.right_bottom.y or area.right_bottom[2]

local min_x = math.floor(lt_x)
local min_y = math.floor(lt_y)
local max_x = math.ceil(rb_x) - 1
local max_y = math.ceil(rb_y) - 1

local tiles = {}
local idx = 1
for x = min_x, max_x do
for y = min_y, max_y do
local is_land = include_island and (math.abs(x) <= r and math.abs(y) <= r)
local chosen = ocean_tile
if is_land then
chosen = (x < 0) and land_tile or land_alt_tile
end
tiles[idx] = { name = chosen, position = { x, y } }
idx = idx + 1
end
end

if #tiles > 0 then
surface.set_tiles(tiles, false)
end

-- Clean up any generated decoratives or non-player entities in this area
surface.destroy_decoratives({ area = { { min_x, min_y }, { max_x + 1, max_y + 1 } } })

if destroy_entities then
local entities = surface.find_entities({ { min_x, min_y }, { max_x + 1, max_y + 1 } })
for _, entity in ipairs(entities) do
if entity.valid and entity.type ~= "character" then
entity.destroy()
end
end
end
end

-- Spawn a circular resource patch centered at (cx, cy) with radius r
local function spawn_resource_circle(surface, resource_name, cx, cy, radius, amount)
if not entity_exists(resource_name) then return end
for dx = -radius, radius do
for dy = -radius, radius do
if (dx * dx + dy * dy) <= (radius * radius) then
surface.create_entity({
name = resource_name,
position = { cx + dx + 0.5, cy + dy + 0.5 },
amount = amount
})
end
end
end
end

-- Create a chest at pos and populate it with validated item stacks
local function spawn_starter_chest(surface, pos, items)
local chest_name = entity_exists("iron-chest") and "iron-chest" or "wooden-chest"
local chest = surface.create_entity({
name = chest_name,
position = pos,
force = "player"
})
if chest and chest.valid then
local inv = chest.get_inventory(defines.inventory.chest)
if inv then
for _, stack in ipairs(items) do
if item_exists(stack.name) then
inv.insert({ name = stack.name, count = stack.count })
end
end
end
end
end

-- Synchronously generate chunks around {0,0}, paint the island once, and lock it
local function build_surface_island(surface, cfg)
surface.request_to_generate_chunks({ 0, 0 }, 3)
surface.force_generate_chunk_requests()

paint_area_island(
surface,
{ left_top = { -96, -96 }, right_bottom = { 96, 96 } },
cfg,
true,
true
)
end

-- Configure Vulcanus starter island, patches, rocks, and bootstrap chest
local function setup_vulcanus()
storage.ready = storage.ready or {}
if storage.ready.vulcanus then return end

local vulcanus = game.surfaces["vulcanus"]
if not vulcanus then
if game.planets and game.planets["vulcanus"] then
vulcanus = game.planets["vulcanus"].create_surface()
end
end
if not vulcanus then return end

local cfg = PLANETS.vulcanus
build_surface_island(vulcanus, cfg)

-- Sulfuric acid vent
if entity_exists("sulfuric-acid-geyser") then
vulcanus.create_entity({
name = "sulfuric-acid-geyser",
position = { -8.5, -8.5 },
amount = 300000
})
end

-- Starter resource patches (13 tiles each)
spawn_resource_circle(vulcanus, "calcite", 8, -8, 2, 350)        -- 4,550 calcite
spawn_resource_circle(vulcanus, "coal", -8, 8, 2, 600)          -- 7,800 coal
spawn_resource_circle(vulcanus, "tungsten-ore", 8, 8, 2, 400)   -- 5,200 tungsten

-- Harvestable volcanic rocks for immediate stone/coal/tungsten kickstart
local rock_positions = { { -4.5, -3.5 }, { 4.5, -4.5 }, { -3.5, 4.5 } }
for _, rpos in ipairs(rock_positions) do
if entity_exists("big-volcanic-rock") then
vulcanus.create_entity({ name = "big-volcanic-rock", position = rpos })
end
end

-- Starter chest with 2 Foundries + essentials + 4 Accumulators for 90s day/night cycle
spawn_starter_chest(vulcanus, { 0.5, -2.5 }, {
{ name = "foundry", count = 2 },
{ name = "offshore-pump", count = 2 },
{ name = "pumpjack", count = 2 },
{ name = "chemical-plant", count = 2 },
{ name = "assembling-machine-1", count = 2 },
{ name = "electric-mining-drill", count = 4 },
{ name = "big-mining-drill", count = 1 },
{ name = "solar-panel", count = 8 },
{ name = "accumulator", count = 4 },
{ name = "medium-electric-pole", count = 25 },
{ name = "pipe", count = 100 },
{ name = "pipe-to-ground", count = 20 },
{ name = "transport-belt", count = 100 },
{ name = "inserter", count = 30 },
{ name = "calcite", count = 100 },
{ name = "stone", count = 50 },
{ name = "iron-plate", count = 50 },
{ name = "copper-plate", count = 50 }
})

storage.ready.vulcanus = true
end

-- Configure Fulgora, Gleba, and Aquilo when their surfaces are created
local function setup_other_planet(surface)
local name = surface.name
local cfg = PLANETS[name]
if not cfg or name == "vulcanus" then return end

storage.ready = storage.ready or {}
if storage.ready[name] then return end

build_surface_island(surface, cfg)

if name == "fulgora" then
-- ~29M scrap so Holmium is never capped on a single Skyblock island
spawn_resource_circle(surface, "scrap", 0, 0, 3, 1000000)
spawn_starter_chest(surface, { 0.5, -5.5 }, {
{ name = "recycler", count = 2 },
{ name = "lightning-rod", count = 2 },
{ name = "accumulator", count = 4 },
{ name = "medium-electric-pole", count = 15 },
{ name = "transport-belt", count = 50 },
{ name = "inserter", count = 20 }
})
elseif name == "gleba" then
if entity_exists("yumako-tree") then
surface.create_entity({ name = "yumako-tree", position = { -5.5, 0.5 } })
end
if entity_exists("jellystem") then
surface.create_entity({ name = "jellystem", position = { 5.5, 0.5 } })
end
spawn_starter_chest(surface, { 0.5, -4.5 }, {
{ name = "biochamber", count = 1 },
{ name = "yumako-seed", count = 10 },
{ name = "jellynut-seed", count = 10 },
{ name = "yumako", count = 10 },
{ name = "jellynut", count = 10 },
{ name = "bioflux", count = 20 },
{ name = "pentapod-egg", count = 5 }
})
elseif name == "aquilo" then
if entity_exists("lithium-brine") then
surface.create_entity({ name = "lithium-brine", position = { -5.5, 0.5 }, amount = 300000 })
end
if entity_exists("fluorine-vent") then
surface.create_entity({ name = "fluorine-vent", position = { 5.5, 0.5 }, amount = 300000 })
end
spawn_starter_chest(surface, { 0.5, -4.5 }, {
{ name = "heating-tower", count = 2 },
{ name = "heat-pipe", count = 20 },
{ name = "offshore-pump", count = 1 },
{ name = "chemical-plant", count = 1 },
{ name = "solar-panel", count = 4 },
{ name = "solid-fuel", count = 50 }
})
end

storage.ready[name] = true
end

-- Teleport player safely onto Vulcanus starter island
local function move_player_to_vulcanus(player)
if not (player and player.valid) then return end
setup_vulcanus()

local vulcanus = game.surfaces["vulcanus"]
if not vulcanus then return end

if player.surface.name ~= "vulcanus" then
local safe_pos = vulcanus.find_non_colliding_position("character", { 0.5, 1.5 }, 8, 0.5) or { 0.5, 1.5 }
player.teleport(safe_pos, vulcanus)
end
player.force.chart(vulcanus, { { -64, -64 }, { 64, 64 } })
end

-- Unlock starter Skyblock technologies on player force
local function unlock_starter_techs(force)
if not force then return end
local techs = {
"planet-discovery-vulcanus",
"foundry",
"calcite-processing",
"landfill"
}
for _, tech_name in ipairs(techs) do
local tech = force.technologies[tech_name]
if tech and not tech.researched then
tech.researched = true
end
end
end

script.on_init(function()
storage.ready = storage.ready or {}

-- Disable Freeplay crashsite/intro cutscene so it never overrides our spawn
if remote.interfaces["freeplay"] then
if remote.interfaces["freeplay"]["set_disable_crashsite"] then
remote.call("freeplay", "set_disable_crashsite", true)
end
if remote.interfaces["freeplay"]["set_skip_intro"] then
remote.call("freeplay", "set_skip_intro", true)
end
end

if game.forces["player"] then
unlock_starter_techs(game.forces["player"])
end

setup_vulcanus()

for _, player in pairs(game.players) do
move_player_to_vulcanus(player)
end
end)

script.on_configuration_changed(function()
storage.ready = storage.ready or {}
if game.forces["player"] then
unlock_starter_techs(game.forces["player"])
end
end)

script.on_event(defines.events.on_player_created, function(event)
local player = game.get_player(event.player_index)
if player then
unlock_starter_techs(player.force)
move_player_to_vulcanus(player)
end
end)

script.on_event(defines.events.on_cutscene_cancelled, function(event)
local player = game.get_player(event.player_index)
if player then
move_player_to_vulcanus(player)
end
end)

script.on_event(defines.events.on_surface_created, function(event)
local surface = game.get_surface(event.surface_index)
if not surface then return end
if surface.name == "vulcanus" then
setup_vulcanus()
elseif PLANETS[surface.name] then
setup_other_planet(surface)
end
end)

script.on_event(defines.events.on_chunk_generated, function(event)
local surface = event.surface
if not (surface and surface.valid) then return end

local cfg = PLANETS[surface.name]
if not cfg then return end

storage.ready = storage.ready or {}
if not storage.ready[surface.name] then return end

-- Never overwrite the central island area once built
local lt_x = event.area.left_top.x or event.area.left_top[1]
local lt_y = event.area.left_top.y or event.area.left_top[2]
local rb_x = event.area.right_bottom.x or event.area.right_bottom[1]
local rb_y = event.area.right_bottom.y or event.area.right_bottom[2]
local lock = cfg.lock_radius or 32

if rb_x > -lock and lt_x < lock and rb_y > -lock and lt_y < lock then
return
end

-- Paint all outer chunks purely as ocean and strip generated entities/decoratives
paint_area_island(surface, event.area, cfg, false, true)
end)