-- rcb_seats.luau (only in the test copy of GTA 6): every 3 s, when it changes: how many seats the car has, who sits where (person, seen or not, place in the car's axes right/ahead/up)
local wait, last = 0, ""
local function call(name: string, sig: string, ...): ...any   -- a place comes back as three numbers
    local r = table.pack(pcall(vise.native.call, name, sig, ...))
    if not r[1] then vise.log("rcb_seats: " .. name .. ": " .. tostring(r[2])); return nil end
    return table.unpack(r, 2, r.n)
end
local function there(p: any): boolean return p ~= nil and call("ENTITY::DOES_ENTITY_EXIST", "h->b", p) == true end
vise.on_tick(function(dt: number)
    wait += dt
    if wait < 3 then return end
    wait = 0
    if not vise.native.available() then return end
    local me = call("PLAYER::PLAYER_PED_ID", "->h")
    if not there(me) or call("PED::IS_PED_IN_ANY_VEHICLE", "h,b,b,b->b", me, false, false, false) ~= true then return end
    local car = call("PED::GET_VEHICLE_PED_IS_USING", "h,b->h", me, false)
    if not there(car) then return end
    local model = call("ENTITY::GET_ENTITY_MODEL", "h->u64", car)
    local t = "seats " .. tostring(call("VEHICLE::GET_VEHICLE_MODEL_NUMBER_OF_SEATS", "u64->i32", model)) .. " passengers " .. tostring(call("VEHICLE::GET_VEHICLE_MAX_NUMBER_OF_PASSENGERS", "h->i32", car)) .. " mine " .. tostring(call("PED::GET_SEAT_PED_IS_USING", "h->i32", me))
    for seat = -1, 6 do
        local p = call("VEHICLE::GET_PED_IN_VEHICLE_SEAT", "h,i32->h", car, seat)
        if there(p) then
            local ax, ay, az = call("ENTITY::GET_ENTITY_COORDS", "h,b->v3", p, true)
            local x, y, z = call("ENTITY::GET_OFFSET_FROM_ENTITY_GIVEN_WORLD_COORDS", "h,v3->v3", car, ax, ay, az)
            t ..= string.format(" | %d: %08x %s", seat, (call("ENTITY::GET_ENTITY_MODEL", "h->u64", p) or 0) % 4294967296, if call("ENTITY::IS_ENTITY_VISIBLE", "h->b", p) == true then "seen" else "HIDDEN")
            if x then t ..= string.format(" %.2f %.2f %.2f", x, y, z) end
        else t ..= " | " .. seat .. (if call("VEHICLE::IS_VEHICLE_SEAT_FREE", "h,i32->b", car, seat) == true then ": free" else ": none") end
    end
    if t ~= last then last = t; vise.log("rcb_seats: " .. t) end
end)
