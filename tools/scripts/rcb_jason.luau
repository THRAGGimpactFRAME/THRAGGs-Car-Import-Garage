-- rcb_jason.luau (only in the test copy of GTA 6): play as Jason. Looks every 3 seconds, stops as soon as the player is Jason.
-- The calls and their order are those of VISE's own example scripts/examples/protagonist_switcher.luau (MIT).
local JASON = 0x072B3FF4
local wait, tries, done, last = 0, 0, false, ""
local function say(t: string) if t ~= last then last = t; vise.log("rcb_jason: " .. t) end end
local function call(name: string, sig: string, ...): any
    local ok, v = pcall(vise.native.call, name, sig, ...)
    return if ok then v else nil
end
local function jason(): any
    local ped = call("PLAYER::_GET_PARTNER_PED", "->h")
    if call("PLAYER::_GET_PARTNER_PLAYER_CHARACTER_HASH", "->u32") == JASON and ped ~= nil and call("ENTITY::DOES_ENTITY_EXIST", "h->b", ped) == true then return ped end
    if call("PERSCHAR::_IS_PERSISTENT_CHARACTER_ENTITY_READY", "u32->b", JASON) ~= true then return nil end
    local index = call("PERSCHAR::_QUERY_PERSCHAR_INDEX_FROM_HASH", "u32->h", JASON)
    if index == nil or not vise.native.handle_valid(index) then return nil end
    ped = call("PERSCHAR::_GET_PERSCHAR_PED_INDEX", "h->h", index)
    return if ped ~= nil and call("ENTITY::DOES_ENTITY_EXIST", "h->b", ped) == true then ped else nil
end
vise.on_tick(function(dt: number)
    if done then return end
    wait += dt
    if wait < 3 then return end
    wait = 0
    if not vise.native.available() then return end
    local now = call("PLAYER::_GET_PLAYER_CHARACTER_HASH", "i32->u32", 0)
    if now == JASON then done = true; say("the player is Jason"); return end
    if type(now) ~= "number" or now == 0 then return end
    if call("PLAYER::_GET_PLAYER_CHARACTER_SWAP_ACTIVE", "->b") == true then return end
    tries += 1
    local ped = jason()
    if ped == nil then say(string.format("the player is 0x%08X, Jason is not near", now)); return end
    if call("PLAYER::_IS_PROTAGONIST_PED_READY_FOR_SWITCH", "h->b", ped) ~= true then say("Jason is there, but not ready yet"); return end
    say("switching to Jason: " .. tostring(call("PLAYER::_CHANGE_PLAYER_TO_PED", "i32,h,b,b,b->b", 0, ped, false, false, false)))
end)
