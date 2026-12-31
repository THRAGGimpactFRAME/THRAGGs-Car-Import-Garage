-- rcb_show.luau (only in the test copy of GTA 6): tries ways to make the player visible again, one per 1.5 seconds, and writes what helps
local t, n = 0, 0
local function call(name: string, sig: string, ...): any
    local ok, v = pcall(vise.native.call, name, sig, ...)
    if not ok then vise.log("rcb_vis: error " .. name .. " " .. tostring(v)) end
    return if ok then v else nil
end
local ways = {"player for 1 s", "car once", "car off and on", "player off and on"}
vise.on_tick(function(dt: number)
    if not vise.native.available() then return end
    t += dt
    local me = call("PLAYER::PLAYER_PED_ID", "->h"); local car = call("PED::GET_VEHICLE_PED_IS_USING", "h,b->h", me, false)
    local k = math.floor(t / 1.5) + 1
    if k ~= n then
        if n > 0 then vise.log(string.format("rcb_vis: way %d (%s): player %s", n, ways[n] or "-", tostring(call("ENTITY::IS_ENTITY_VISIBLE", "h->b", me)))) end
        n = k
        if k == 2 or k == 3 then if k == 3 then call("ENTITY::SET_ENTITY_VISIBLE", "h,b->", car, false) end; call("ENTITY::SET_ENTITY_VISIBLE", "h,b->", car, true) end
        if k == 4 then call("ENTITY::SET_ENTITY_VISIBLE", "h,b->", me, false); call("ENTITY::SET_ENTITY_VISIBLE", "h,b->", me, true) end
    end
    if k == 1 then call("ENTITY::SET_ENTITY_VISIBLE", "h,b->", me, true) end
end)
