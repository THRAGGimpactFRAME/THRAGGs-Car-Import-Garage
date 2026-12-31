-- rcb_lucia.luau (only in the test copy of GTA 6): writes where Lucia stands, seen from the car (right, ahead, up), twice a second. While she is hidden she still blocks the way: the door hits her and breaks off,
-- Jason falls over her. So she is put 14 m away when she stands within 6 m of the car.
local LUCIA = 0xD058819F
local wait, last = 0, ""
local car: any = nil
local function say(t: string) if t ~= last then last = t; vise.log("rcb_lucia: " .. t) end end
local function call(name: string, sig: string, ...): (any, any, any)
    local ok, a, b, c = pcall(vise.native.call, name, sig, ...)
    if not ok then say(name .. ": " .. tostring(a)); return nil end
    return a, b, c
end
local function there(p: any): boolean return p ~= nil and call("ENTITY::DOES_ENTITY_EXIST", "h->b", p) == true end
vise.on_tick(function(dt: number)
    wait += dt
    if wait < .25 then return end
    wait = 0
    if not vise.native.available() then return end
    local me = call("PLAYER::PLAYER_PED_ID", "->h")
    if not there(me) then return end
    if call("PED::IS_PED_IN_ANY_VEHICLE", "h,b,b,b->b", me, false, false, false) == true then local c = call("PED::GET_VEHICLE_PED_IS_USING", "h,b->h", me, false); if there(c) then car = c end end
    if not there(car) then car = nil; return end
    local ped = call("PLAYER::_GET_PARTNER_PED", "->h")
    if not there(ped) and call("PERSCHAR::_IS_PERSISTENT_CHARACTER_ENTITY_READY", "u32->b", LUCIA) == true then
        local index = call("PERSCHAR::_QUERY_PERSCHAR_INDEX_FROM_HASH", "u32->h", LUCIA)
        if index ~= nil and vise.native.handle_valid(index) then ped = call("PERSCHAR::_GET_PERSCHAR_PED_INDEX", "h->h", index) end
    end
    if not there(ped) then say("nowhere"); return end
    local x, y, z = call("ENTITY::GET_ENTITY_COORDS", "h,b->v3", ped, true)
    if x == nil then return end
    local r, f, u = call("ENTITY::GET_OFFSET_FROM_ENTITY_GIVEN_WORLD_COORDS", "h,v3->v3", car, x, y, z)
    if r == nil then return end
    if call("PED::IS_PED_IN_ANY_VEHICLE", "h,b,b,b->b", ped, false, false, false) ~= true and math.abs(r) < 6 and math.abs(f) < 6 and call("ENTITY::IS_ENTITY_VISIBLE", "h->b", ped) ~= true then
        call("ENTITY::SET_ENTITY_COORDS_NO_OFFSET", "h,v3,b,b,b,f32->", ped, x + 10, y + 10, z, false, false, false, 0)
        say("moved away"); return
    end
    say(string.format("right %.1f ahead %.1f up %.1f %s", r, f, u, call("ENTITY::IS_ENTITY_VISIBLE", "h->b", ped) == true and "seen" or "HIDDEN"))
end)
