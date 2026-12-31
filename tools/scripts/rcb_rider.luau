-- rcb_rider.luau (only in the test copy of GTA 6): puts Lucia on seat SEAT of the car that Jason sits in. With -1 she takes the wheel as soon as Jason sits elsewhere, so he stays there and can be looked at (she herself is kept hidden by the game).
-- Lucia has to be near; else nothing happens.
local LUCIA = 0xD058819F
local SEAT = -1   -- -1 driver, 0 front passenger, 1 behind the driver, 2 behind the passenger: riders.sh changes this line in the copy that the game reads
local wait, last = 0, ""
local function say(t: string) if t ~= last then last = t; vise.log("rcb_rider: " .. t) end end
local function call(name: string, sig: string, ...): any
    local ok, v = pcall(vise.native.call, name, sig, ...)
    if not ok then say(name .. ": " .. tostring(v)) end
    return if ok then v else nil
end
local function there(p: any): boolean return p ~= nil and call("ENTITY::DOES_ENTITY_EXIST", "h->b", p) == true end
vise.on_tick(function(dt: number)
    wait += dt
    if wait < .1 then return end
    wait = 0
    if not vise.native.available() then return end
    local me = call("PLAYER::PLAYER_PED_ID", "->h")
    if not there(me) or call("PED::IS_PED_IN_ANY_VEHICLE", "h,b,b,b->b", me, false, false, false) ~= true then return end
    local car = call("PED::GET_VEHICLE_PED_IS_USING", "h,b->h", me, false)
    if not there(car) then say("no car handle"); return end
    if call("ENTITY::IS_ENTITY_VISIBLE", "h->b", me) ~= true then call("ENTITY::SET_ENTITY_VISIBLE", "h,b->", me, true); say("the player made visible") end   -- 27 Dec: as passenger next to the hidden Lucia the game hid Jason too
    local who = call("VEHICLE::GET_PED_IN_VEHICLE_SEAT", "h,i32->h", car, SEAT)
    if SEAT == -1 and who ~= nil and call("PED::GET_SEAT_PED_IS_USING", "h->i32", me) == -1 then return end
    if there(who) then
        if call("ENTITY::IS_ENTITY_VISIBLE", "h->b", who) ~= true then call("ENTITY::SET_ENTITY_VISIBLE", "h,b->", who, true); say("made visible") end   -- the game hides Lucia while Jason is played
        return
    end
    local ped = call("PLAYER::_GET_PARTNER_PED", "->h")
    if not there(ped) and call("PERSCHAR::_IS_PERSISTENT_CHARACTER_ENTITY_READY", "u32->b", LUCIA) == true then
        local index = call("PERSCHAR::_QUERY_PERSCHAR_INDEX_FROM_HASH", "u32->h", LUCIA)
        if index ~= nil and vise.native.handle_valid(index) then ped = call("PERSCHAR::_GET_PERSCHAR_PED_INDEX", "h->h", index) end
    end
    if not there(ped) then say("Lucia is not near"); return end
    call("PED::SET_PED_INTO_VEHICLE", "h,h,i32->", ped, car, SEAT)
    say("Lucia put into seat " .. SEAT)
end)
