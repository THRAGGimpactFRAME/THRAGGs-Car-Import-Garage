-- rcb_vis.luau (only in the test copy of GTA 6): writes each change of "can be seen" of the player and of the car they sit in, with the time
local t, last = 0, ""
local function call(name: string, sig: string, ...): any
    local ok, v = pcall(vise.native.call, name, sig, ...)
    return if ok then v else nil
end
vise.on_tick(function(dt: number)
    t += dt
    if not vise.native.available() then return end
    local me = call("PLAYER::PLAYER_PED_ID", "->h")
    if me == nil or call("ENTITY::DOES_ENTITY_EXIST", "h->b", me) ~= true then return end
    local car = call("PED::GET_VEHICLE_PED_IS_USING", "h,b->h", me, false)
    local there = car ~= nil and call("ENTITY::DOES_ENTITY_EXIST", "h->b", car) == true
    local s = "player " .. tostring(call("ENTITY::IS_ENTITY_VISIBLE", "h->b", me)) .. " car " .. (if there then tostring(call("ENTITY::IS_ENTITY_VISIBLE", "h->b", car)) .. string.format(" %08x", (call("ENTITY::GET_ENTITY_MODEL", "h->u64", car) or 0) % 4294967296) else "none")
    if s ~= last then last = s; vise.log(string.format("rcb_vis: %.2f %s", t, s)) end
end)
