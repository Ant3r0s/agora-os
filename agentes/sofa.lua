-- Salta los tramos que nimbo_sofa.py ha pedido a SponsorBlock. Llegan por «script-message nimbo-tramos a,b;c,d».
local parts = {}
mp.register_script_message('nimbo-tramos', function(text)
    parts = {}
    for a, b in text:gmatch('([%d%.]+),([%d%.]+)') do parts[#parts + 1] = {tonumber(a), tonumber(b)} end
end)
mp.register_event('start-file', function() parts = {} end)
mp.observe_property('time-pos', 'number', function(_, now)
    if not now then return end
    for i, p in ipairs(parts) do
        if now >= p[1] and now < p[2] - 0.4 then
            table.remove(parts, i)          -- una sola vez: si vuelves atrás es porque quieres verlo
            mp.set_property_number('time-pos', p[2])
            mp.osd_message('Patrocinio saltado', 2)
            return
        end
    end
end)
