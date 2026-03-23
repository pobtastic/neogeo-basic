-- Find cartridge sfix region
local frame = 0
emu.register_frame_done(function()
    frame = frame + 1
    if frame == 10 then
        -- Try cslot1 and cslot1:rom devices for fixed region
        local devnames = {":cslot1", ":cslot1:rom", ":"}
        local region_names = {"fixed", "sfix", "cart_fixed", "y"}

        for _, dname in ipairs(devnames) do
            local dev = manager.machine.devices[dname]
            if dev then
                print("Device: " .. dname)
                for _, rname in ipairs(region_names) do
                    local ok, rg = pcall(function() return dev:memregion(rname) end)
                    if ok and rg then
                        local b0 = rg:read_u8(0x900)
                        print(string.format("  Region '%s': size=%d, tile0x48[0]=%02X",
                            rname, rg.size, b0))
                    end
                end
                -- Also try all subregions by enumerating
                print("  Enumerating " .. dname .. " subdevices:")
                for sname, sdev in pairs(dev.subdevices) do
                    print("    sub: " .. sname)
                end
            end
        end

        -- Check what MAME has in the "fixed" dataarea for our game
        -- The system sfix is at :fixed; our cart sfix should be somewhere under :cslot1
        local root = manager.machine.root_device
        local ok, rg = pcall(function() return root:memregion(":cslot1:rom:fixed") end)
        if ok and rg then
            print(string.format("':cslot1:rom:fixed' found! tile0x48[0]=%02X", rg:read_u8(0x900)))
        end

        -- Try the lspc/spritegen device for sfix data
        local lspc = manager.machine.devices[":spritegen"]
        if lspc then
            for sname, sdev in pairs(lspc.subdevices) do
                print("spritegen sub: " .. sname)
            end
        end

        manager.machine:exit()
    end
end)
