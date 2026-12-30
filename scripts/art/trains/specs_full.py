"""Complete specification catalog for all 170 RT2 vehicles (66 engines, 35 tenders/B-units, 69 wagons).

Lengths are derived from RT2's vehicle coupling length (`veh_len / 64 * 15.0` meters) so
coupled cars align cleanly without overlapping or drifting apart. Historic liveries are
expressed purely by colour and geometry (no real logos or company names).
"""

from materials import painted_metal, painted_boards, boiler_iron, wood

TILE_METERS = 15.0


def mlen(veh_len):
    return (veh_len / 64.0) * TILE_METERS


def get_all_specs(pal):
    # Rich custom livery paints (weathered satin/matte railway finishes, no plastic gloss)
    yellow_roc = painted_metal("yellow_roc", (0.76, 0.56, 0.09), roughness=0.52, metallic=0.08, coat=0.02)
    green_forest = painted_metal("green_forest", (0.048, 0.20, 0.082), roughness=0.54, metallic=0.12, coat=0.02)
    green_olive = painted_metal("green_olive", (0.14, 0.19, 0.078), roughness=0.60, metallic=0.10, coat=0.0)
    green_lner = painted_metal("green_lner", (0.11, 0.32, 0.095), roughness=0.50, metallic=0.12, coat=0.04)
    green_emerald = painted_metal("green_emerald", (0.045, 0.30, 0.13), roughness=0.46, metallic=0.14, coat=0.05)
    green_brunswick = painted_metal("green_brunswick", (0.052, 0.088, 0.052), roughness=0.50, metallic=0.18, coat=0.04)
    blue_garter = painted_metal("blue_garter", (0.065, 0.24, 0.50), roughness=0.46, metallic=0.16, coat=0.06)
    blue_royal = painted_metal("blue_royal", (0.055, 0.15, 0.46), roughness=0.50, metallic=0.14, coat=0.04)
    blue_steel = painted_metal("blue_steel", (0.14, 0.21, 0.28), roughness=0.54, metallic=0.24, coat=0.02)
    teal_j3a = painted_metal("teal_j3a", (0.26, 0.48, 0.52), roughness=0.46, metallic=0.22, coat=0.06)
    orange_daylight = painted_metal("orange_daylight", (0.72, 0.21, 0.038), roughness=0.46, metallic=0.12, coat=0.06)
    orange_tgv = painted_metal("orange_tgv", (0.80, 0.24, 0.038), roughness=0.42, metallic=0.12, coat=0.08)
    burgundy = painted_metal("burgundy", (0.34, 0.042, 0.058), roughness=0.48, metallic=0.14, coat=0.05)
    tuscan = painted_metal("tuscan", (0.30, 0.060, 0.048), roughness=0.54, metallic=0.12, coat=0.02)
    copper_red = painted_metal("copper_red", (0.52, 0.18, 0.062), roughness=0.52, metallic=0.18, coat=0.03)
    silver_body = painted_metal("silver_body", (0.58, 0.60, 0.63), roughness=0.38, metallic=0.68, coat=0.04, soot_top=0.24)
    white_clean = painted_metal("white_clean", (0.76, 0.76, 0.73), roughness=0.52, metallic=0.04, coat=0.04, soot_top=0.22)
    cream = painted_metal("cream", (0.72, 0.66, 0.49), roughness=0.58, metallic=0.04, coat=0.0, soot_top=0.24)
    yellow_cattle = painted_boards("yellow_cattle", (0.72, 0.48, 0.068), roughness=0.72, grime=0.48)
    yellow_warn = painted_metal("yellow_warn", (0.82, 0.62, 0.06), roughness=0.48, metallic=0.06, coat=0.02)
    brown_box = painted_boards("brown_box", (0.32, 0.12, 0.055), roughness=0.74, grime=0.48)
    brown_dark = painted_boards("brown_dark", (0.17, 0.088, 0.045), roughness=0.72, grime=0.48)
    amber_tank = painted_metal("amber_tank", (0.64, 0.39, 0.075), roughness=0.52, metallic=0.18, coat=0.02, grime=0.45)
    blue_chem = painted_metal("blue_chem", (0.065, 0.22, 0.38), roughness=0.54, metallic=0.20, coat=0.02, grime=0.45)
    olive_mil = painted_boards("olive_mil", (0.16, 0.19, 0.10), roughness=0.80, grime=0.52)
    slate_dark = boiler_iron("slate_dark", (0.075, 0.082, 0.094), roughness=0.46)
    graphite = boiler_iron("graphite", (0.12, 0.128, 0.135), roughness=0.48)
    red_bright = painted_metal("red_bright", (0.58, 0.060, 0.042), roughness=0.48, metallic=0.10, coat=0.04)
    purple_plum = painted_boards("purple_plum", (0.26, 0.085, 0.17), roughness=0.62)
    tan_sand = painted_boards("tan_sand", (0.54, 0.44, 0.29), roughness=0.74, grime=0.46)
    cream_board = painted_boards("cream_board", (0.72, 0.66, 0.49), roughness=0.62)
    green_board = painted_boards("green_board", (0.052, 0.21, 0.085), roughness=0.66)
    orange_board = painted_boards("orange_board", (0.66, 0.22, 0.042), roughness=0.64)
    blue_board = painted_boards("blue_board", (0.065, 0.22, 0.48), roughness=0.62)
    white_board = painted_boards("white_board", (0.76, 0.76, 0.73), roughness=0.62)

    def steam(veh_len, wheels, stack="straight", **kw):
        d = {
            "kind": "steam",
            "veh_len": veh_len,
            "length": mlen(veh_len),
            "dirs": 8,
            "wheels": wheels,
            "drive_r": 0.72,
            "lead_r": 0.40,
            "trail_r": 0.46,
            "boiler_r": 0.70,
            "stack": stack,
            "stack_h": 1.15,
            "cab_len": min(2.25, mlen(veh_len) * 0.24),
            "cab_w": 2.68,
            "cab_h": 1.96,
            "mat_boiler": pal["iron"],
            "mat_smokebox": pal["smokebox"],
            "mat_cab": pal["iron"],
            "mat_roof": pal["roof_dark"],
            "mat_trim": pal["brass"],
            "mat_dome": pal["iron"],
            "mat_wheel": pal["chassis"],
            "mat_pilot": pal["chassis"],
            "pilot": "american_slatted",
        }
        d.update(kw)
        return d

    def tender(veh_len, mat_body, mat_trim=None, **kw):
        d = {
            "kind": "tender",
            "veh_len": veh_len,
            "length": mlen(veh_len),
            "body_ratio": 0.84,
            "dirs": 8,
            "width": 2.54,
            "height": 1.44,
            "fuel": "coal",
            "mat_body": mat_body,
            "mat_trim": mat_trim if mat_trim is not None else pal["brass"],
        }
        d.update(kw)
        return d

    S = {}

    # =========================================================================
    # 1. EARLY STEAM LOCOMOTIVES & TENDERS (up to ~1900)
    # =========================================================================
    S["strev"] = {"kind": "trevithick", "veh_len": 24, "length": mlen(24), "dirs": 8, "mat_cab": pal["red_american"]}
    S["ttrev"] = {"kind": "barrel_tender", "veh_len": 15, "length": mlen(15), "dirs": 8, "mat_body": pal["red_american"]}

    S["sroc_"] = {"kind": "rocket", "veh_len": 22, "length": mlen(22), "dirs": 8, "mat_boiler": yellow_roc}
    S["troc_"] = {"kind": "barrel_tender", "veh_len": 14, "length": mlen(14), "dirs": 8, "mat_body": yellow_roc}

    S["sdew_"] = {"kind": "dewitt", "veh_len": 24, "length": mlen(24), "dirs": 8, "mat_boiler": yellow_roc}
    S["tdew_"] = {"kind": "barrel_tender", "veh_len": 19, "length": mlen(19), "dirs": 8, "mat_body": yellow_roc}

    # John Bull (1831): open rear footplate (NO cab!), green boiler, brass haystack firebox, 2-wheel wooden cowcatcher!
    S["sbul_"] = {"kind": "john_bull", "veh_len": 39, "length": mlen(39), "dirs": 8, "mat_boiler": green_forest}
    S["tbul_"] = tender(19, green_forest, pal["brass"], width=2.20, height=1.22, fuel="wood", european=True)

    # Prussian 4-2-0 (1838): open footplate with weatherboard (NO enclosed American cab!), olive boiler, brass haystack dome!
    S["spru_"] = steam(35, (4, 2, 0), stack="tall_early", stack_h=1.48, boiler_r=0.58, drive_r=0.82, cab_style="weatherboard", firebox_style="haystack", sand_dome=False, bell=False, headlamp=False, cab_h=1.55, mat_boiler=green_olive, mat_cab=green_olive, mat_dome=pal["brass"], mat_wheel=yellow_roc, mat_pilot=pal["red_american"], pilot="european")
    S["tpru_"] = tender(21, green_olive, pal["brass"], width=2.24, height=1.24, european=True)

    # Iron Duke 4-2-2 (1855): NO cab (Victorian weatherboard), ONE HUGE single driver with curved splasher, RT2 royal blue & gold livery!
    S["s422_"] = steam(49, (4, 2, 2), stack="straight", stack_h=1.30, boiler_r=0.66, drive_r=1.06, lead_r=0.48, trail_r=0.48, cab_style="weatherboard", splashers=True, inside_cylinders=True, sand_dome=False, bell=False, headlamp=False, cab_h=1.72, mat_boiler=blue_royal, mat_smokebox=pal["iron"], mat_cab=blue_royal, mat_trim=pal["gold_trim"], mat_dome=pal["brass"], mat_wheel=blue_royal, mat_pilot=pal["red_american"], mat_frame_outside=pal["gold_trim"], pilot="european")
    S["t422_"] = tender(39, blue_royal, pal["gold_trim"], width=2.50, height=1.38, european=True)

    # 4-4-0 American (classic red cab/pilot/wheels, satin silver-iron boiler, brass domes & diamond stack!)
    S["s440_"] = steam(42, (4, 4, 0), stack="diamond", stack_h=1.28, boiler_r=0.68, drive_r=0.72, cab_len=2.15, cab_w=2.66, cab_h=1.94, mat_boiler=pal["silver_boiler"], mat_cab=pal["red_cab_wood"], mat_dome=pal["brass"], mat_wheel=pal["red_american"], mat_pilot=pal["red_american"])
    S["t440_"] = tender(30, pal["red_american"], pal["brass"], body_ratio=0.82, width=2.48, height=1.38)

    # 4-4-0 American (copper/slate variant)
    S["s440x"] = steam(42, (4, 4, 0), stack="diamond", stack_h=1.30, boiler_r=0.68, drive_r=0.72, cab_len=2.15, cab_w=2.66, cab_h=1.94, mat_boiler=blue_steel, mat_cab=copper_red, mat_dome=pal["brass"], mat_trim=pal["copper"], mat_wheel=copper_red, mat_pilot=copper_red)
    S["t440x"] = tender(30, copper_red, pal["copper"], body_ratio=0.82, width=2.48, height=1.38)

    # Vulcan (1848): bright red 2-4-0T European tank engine with side tanks & open weatherboard!
    S["svulc"] = steam(34, (2, 4, 0), stack="straight", stack_h=1.18, boiler_r=0.58, drive_r=0.66, cab_style="weatherboard", side_tanks=True, sand_dome=False, bell=False, headlamp=False, cab_h=1.68, mat_boiler=pal["red_american"], mat_cab=pal["red_american"], mat_dome=pal["brass"], mat_wheel=pal["red_american"], mat_pilot=pal["red_american"], pilot="european")

    # 0-4-0 Grasshopper/Norris (RT2 terracotta-orange boiler & cab with forest-green stack/cowcatcher & green tender!)
    S["s040_"] = steam(48, (0, 4, 0), stack="balloon", stack_h=1.30, boiler_r=0.68, drive_r=0.68, mat_boiler=copper_red, mat_smokebox=green_forest, mat_cab=copper_red, mat_dome=pal["brass"], mat_wheel=copper_red, mat_pilot=green_forest)
    S["t040_"] = tender(40, green_forest, pal["brass"], width=2.50, height=1.42)

    S["s280_"] = steam(56, (2, 8, 0), stack="straight", stack_h=1.08, boiler_r=0.76, drive_r=0.66, mat_boiler=pal["iron"], mat_smokebox=silver_body, mat_cab=brown_dark, mat_trim=pal["steel"], mat_dome=pal["iron"], mat_wheel=pal["chassis"])
    S["t280_"] = tender(39, slate_dark, pal["steel"], height=1.50)

    S["sshay"] = {"kind": "shay", "veh_len": 63, "length": mlen(63), "dirs": 8, "mat_boiler": pal["iron"], "mat_cab": green_olive}
    S["tshay"] = tender(27, green_olive, pal["brass"], width=2.42, height=1.45, fuel="wood")

    S["s480_"] = steam(56, (4, 8, 0), stack="straight", stack_h=1.06, boiler_r=0.78, drive_r=0.66, mat_boiler=pal["silver_boiler"], mat_smokebox=graphite, mat_cab=slate_dark, mat_trim=pal["gold_trim"], mat_dome=pal["brass"])
    S["t480_"] = tender(39, slate_dark, pal["gold_trim"], height=1.50)

    S["s460_"] = steam(51, (4, 6, 0), stack="straight", stack_h=1.18, boiler_r=0.72, drive_r=0.74, mat_boiler=green_olive, mat_cab=cream_board, mat_dome=pal["brass"], mat_wheel=green_olive, mat_pilot=green_olive)
    S["t460_"] = tender(39, pal["iron"], cream, height=1.45)

    S["s260_"] = steam(53, (2, 6, 0), stack="straight", stack_h=1.16, boiler_r=0.72, drive_r=0.72, mat_boiler=green_forest, mat_cab=pal["red_cab_wood"], mat_dome=pal["brass"], mat_wheel=green_forest, mat_pilot=green_forest)
    S["t260_"] = tender(41, green_forest, pal["brass"], height=1.46)

    # =========================================================================
    # 2. MODERN & STREAMLINED STEAM LOCOMOTIVES & TENDERS (1900+)
    # =========================================================================
    S["s442_"] = steam(63, (4, 4, 2), stack="straight", stack_h=1.08, boiler_r=0.74, drive_r=0.84, mat_boiler=slate_dark, mat_cab=green_olive, mat_trim=pal["brass"], mat_dome=slate_dark, mat_wheel=pal["chassis"])
    S["t442_"] = tender(46, slate_dark, pal["brass"], height=1.52)

    S["s260c"] = steam(53, (2, 6, 0), stack="straight", stack_h=1.14, boiler_r=0.74, drive_r=0.72, cab_len=2.10, camelback=True, mat_boiler=pal["iron"], mat_cab=pal["red_cab_wood"], mat_dome=pal["brass"], mat_wheel=pal["chassis"])
    S["t260c"] = tender(40, pal["iron"], pal["gold_trim"], height=1.46)

    S["s462_"] = steam(69, (4, 6, 2), stack="short_modern", stack_h=0.92, boiler_r=0.80, drive_r=0.84, mat_boiler=pal["blue_dark"], mat_cab=pal["blue_dark"], mat_trim=pal["gold_trim"], mat_dome=pal["blue_dark"], mat_wheel=pal["chassis"])
    S["t462_"] = tender(47, pal["blue_dark"], pal["gold_trim"], height=1.58)

    S["sc57_"] = steam(47, (0, 10, 0), stack="straight", stack_h=1.04, boiler_r=0.74, drive_r=0.60, mat_boiler=pal["iron"], mat_cab=pal["iron"], mat_trim=pal["brass"], mat_dome=pal["iron"], mat_wheel=pal["red_american"], mat_pilot=pal["red_american"], pilot="european")
    S["tc57_"] = tender(35, pal["iron"], pal["red_american"], height=1.46, european=True)

    S["s262_"] = steam(63, (2, 6, 2), stack="straight", stack_h=1.06, boiler_r=0.76, drive_r=0.76, mat_boiler=blue_garter, mat_smokebox=silver_body, mat_cab=blue_garter, mat_trim=pal["gold_trim"], mat_dome=blue_garter, mat_wheel=blue_garter, mat_pilot=blue_garter)
    S["t262_"] = tender(46, blue_garter, pal["gold_trim"], height=1.52)

    S["s440b"] = steam(51, (4, 4, 0), stack="straight", stack_h=1.14, boiler_r=0.72, drive_r=0.80, mat_boiler=pal["iron"], mat_cab=tuscan, mat_trim=pal["gold_trim"], mat_dome=pal["iron"], mat_wheel=tuscan, mat_pilot=tuscan)
    S["t440b"] = tender(42, tuscan, pal["gold_trim"], height=1.48)

    S["sc13h"] = steam(56, (2, 10, 0), stack="short_modern", stack_h=0.96, boiler_r=0.78, drive_r=0.62, mat_boiler=green_olive, mat_cab=green_olive, mat_trim=pal["brass"], mat_dome=green_olive, mat_wheel=pal["red_american"], mat_pilot=pal["red_american"], pilot="european")
    S["tc13h"] = tender(30, green_olive, pal["red_american"], height=1.44, european=True)

    S["s060_"] = steam(51, (0, 6, 0), stack="short_modern", stack_h=0.96, boiler_r=0.76, drive_r=0.66, mat_boiler=graphite, mat_cab=graphite, mat_trim=pal["steel"], mat_dome=graphite, mat_wheel=pal["chassis"])
    S["t060_"] = tender(40, graphite, pal["steel"], height=1.46)

    S["s282_"] = steam(64, (2, 8, 2), stack="short_modern", stack_h=0.90, boiler_r=0.84, drive_r=0.72, mat_boiler=green_forest, mat_smokebox=silver_body, mat_cab=green_forest, mat_trim=pal["steel"], mat_dome=green_forest)
    S["t282_"] = tender(47, green_forest, pal["steel"], height=1.60)

    S["sb12_"] = steam(53, (4, 6, 0), stack="straight", stack_h=1.08, boiler_r=0.72, drive_r=0.80, mat_boiler=green_lner, mat_cab=green_lner, mat_trim=pal["brass"], mat_dome=green_lner, mat_wheel=green_lner, mat_pilot=pal["red_american"], pilot="european")
    S["tb12_"] = tender(30, green_lner, pal["brass"], height=1.44, european=True)

    S["s080_"] = steam(62, (0, 8, 0), stack="short_modern", stack_h=0.92, boiler_r=0.82, drive_r=0.68, mat_boiler=pal["iron"], mat_cab=pal["iron"], mat_trim=white_clean, mat_dome=pal["iron"])
    S["t080_"] = tender(56, pal["iron"], white_clean, height=1.62)

    S["s464_"] = steam(85, (4, 6, 4), stack="short_modern", stack_h=0.86, boiler_r=0.88, drive_r=0.86, mat_boiler=silver_body, mat_smokebox=graphite, mat_cab=red_bright, mat_trim=red_bright, mat_dome=silver_body, dome_style="modern")
    S["t464_"] = tender(62, silver_body, red_bright, width=2.72, height=1.78)

    S["s4884"] = steam(117, (4, 8, 8, 4), stack="short_modern", stack_h=0.84, boiler_r=0.96, drive_r=0.78, cab_len=2.85, cab_w=2.92, cab_h=2.15, mat_boiler=pal["iron"], mat_smokebox=silver_body, mat_cab=pal["iron"], mat_trim=pal["steel"], mat_dome=pal["iron"], dome_style="modern")
    S["t4884"] = tender(65, pal["iron"], pal["steel"], width=2.86, height=1.92)

    # Streamlined Steam Icons
    S["small"] = {"kind": "streamlined_steam", "veh_len": 65, "length": mlen(65), "dirs": 8, "wheels": (4, 6, 2), "nose_style": "wedge", "mat_boiler": blue_garter, "mat_stripe": pal["gold_trim"], "mat_skirt": blue_garter, "mat_wheel": blue_garter}
    S["tmall"] = tender(39, blue_garter, pal["gold_trim"], width=2.76, height=1.75, streamlined=True, european=True)

    S["s464b"] = {"kind": "streamlined_steam", "veh_len": 78, "length": mlen(78), "dirs": 8, "wheels": (4, 6, 4), "nose_style": "bullet", "mat_boiler": teal_j3a, "mat_stripe": silver_body, "mat_skirt": teal_j3a, "mat_wheel": pal["chassis"]}
    S["t464b"] = tender(57, teal_j3a, silver_body, width=2.82, height=1.82, streamlined=True)

    S["s484_"] = {"kind": "streamlined_steam", "veh_len": 87, "length": mlen(87), "dirs": 8, "wheels": (4, 8, 4), "nose_style": "daylight", "mat_boiler": pal["iron"], "mat_stripe": orange_daylight, "mat_stripe2": red_bright, "mat_skirt": pal["iron"], "mat_wheel": pal["chassis"]}
    S["t484_"] = tender(63, pal["iron"], orange_daylight, width=2.84, height=1.86, streamlined=True)

    S["s4444"] = {"kind": "streamlined_steam", "veh_len": 88, "length": mlen(88), "dirs": 8, "wheels": (4, 4, 4, 4), "nose_style": "bullet", "mat_boiler": pal["iron"], "mat_stripe": pal["gold_trim"], "mat_skirt": slate_dark, "mat_wheel": pal["chassis"]}
    S["t4444"] = tender(71, pal["iron"], pal["gold_trim"], width=2.86, height=1.88, streamlined=True)

    S["sdbag"] = {"kind": "streamlined_steam", "veh_len": 79, "length": mlen(79), "dirs": 8, "wheels": (4, 6, 2), "nose_style": "semi", "mat_boiler": green_olive, "mat_stripe": white_clean, "mat_skirt": green_olive, "mat_wheel": red_bright}
    S["tdbag"] = tender(41, green_olive, white_clean, width=2.76, height=1.74, streamlined=True, european=True)

    # =========================================================================
    # 3. DIESEL LOCOMOTIVES (13 engines + 1 B-unit = 14)
    # =========================================================================
    S["df3a_"] = {"kind": "diesel_cab", "veh_len": 68, "length": mlen(68), "dirs": 8, "mat_body": slate_dark, "mat_stripe": orange_daylight, "mat_nose": orange_daylight, "bogie_axles": 2}
    S["df3b_"] = {"kind": "diesel_b", "veh_len": 68, "length": mlen(68), "dirs": 8, "mat_body": slate_dark, "mat_stripe": orange_daylight}
    S["df7a_"] = {"kind": "diesel_cab", "veh_len": 71, "length": mlen(71), "dirs": 8, "mat_body": silver_body, "mat_stripe": red_bright, "mat_nose": red_bright, "bogie_axles": 2}
    S["dpa1_"] = {"kind": "diesel_cab", "veh_len": 90, "length": mlen(90), "dirs": 8, "mat_body": silver_body, "mat_stripe": pal["red_american"], "mat_nose": pal["red_american"], "nose_len": 2.35, "bogie_axles": 3}
    S["dfp45"] = {"kind": "diesel_cab", "veh_len": 97, "length": mlen(97), "dirs": 8, "mat_body": silver_body, "mat_stripe": red_bright, "mat_nose": red_bright, "bogie_axles": 3}
    S["dv200"] = {"kind": "diesel_cab", "veh_len": 78, "length": mlen(78), "dirs": 8, "double_end": True, "mat_body": burgundy, "mat_stripe": silver_body, "mat_nose": burgundy, "nose_len": 1.65, "bogie_axles": 2}
    S["dc55_"] = {"kind": "diesel_cab", "veh_len": 104, "length": mlen(104), "dirs": 8, "double_end": True, "mat_body": green_forest, "mat_stripe": cream, "mat_nose": yellow_warn, "nose_len": 1.85, "bogie_axles": 3}
    S["damd1"] = {"kind": "diesel_cab", "veh_len": 94, "length": mlen(94), "dirs": 8, "mat_body": silver_body, "mat_stripe": blue_royal, "mat_nose": red_bright, "nose_len": 2.25, "bogie_axles": 2}
    S["d232_"] = {"kind": "diesel_cab", "veh_len": 88, "length": mlen(88), "dirs": 8, "double_end": True, "mat_body": red_bright, "mat_stripe": cream, "mat_nose": red_bright, "nose_len": 1.45, "bogie_axles": 3}

    S["dgp9_"] = {"kind": "diesel_hood", "veh_len": 77, "length": mlen(77), "dirs": 8, "mat_body": pal["iron"], "mat_stripe": white_clean, "low_nose": False, "bogie_axles": 2}
    S["dgp18"] = {"kind": "diesel_hood", "veh_len": 73, "length": mlen(73), "dirs": 8, "mat_body": orange_daylight, "mat_cab": green_forest, "mat_stripe": green_forest, "low_nose": True, "bogie_axles": 2}
    S["dsd40"] = {"kind": "diesel_hood", "veh_len": 91, "length": mlen(91), "dirs": 8, "mat_body": red_bright, "mat_stripe": white_clean, "low_nose": True, "bogie_axles": 3}
    S["dsd45"] = {"kind": "diesel_hood", "veh_len": 90, "length": mlen(90), "dirs": 8, "mat_body": blue_royal, "mat_stripe": white_clean, "low_nose": True, "flared_rad": True, "bogie_axles": 3}
    S["d449_"] = {"kind": "diesel_hood", "veh_len": 104, "length": mlen(104), "dirs": 8, "mat_body": pal["blue_dark"], "mat_stripe": yellow_warn, "mat_cab": yellow_warn, "low_nose": True, "wide_cab": True, "flared_rad": True, "bogie_axles": 3}

    # =========================================================================
    # 4. ELECTRIC LOCOMOTIVES (19 engines + 2 B-units = 21)
    # =========================================================================
    S["egg1_"] = {"kind": "electric_gg1", "veh_len": 104, "length": mlen(104), "dirs": 8, "mat_body": green_brunswick}
    S["e1020"] = {"kind": "electric_crocodile", "veh_len": 92, "length": mlen(92), "dirs": 8, "mat_body": green_olive, "mat_wheel": red_bright}
    S["ebe46"] = {"kind": "electric_crocodile", "veh_len": 78, "length": mlen(78), "dirs": 8, "mat_body": brown_dark, "mat_wheel": pal["chassis"]}

    S["ebno3"] = {"kind": "electric_box", "veh_len": 39, "length": mlen(39), "dirs": 8, "steeple": True, "mat_body": green_olive, "mat_stripe": pal["brass"]}
    S["essbe"] = {"kind": "electric_box", "veh_len": 48, "length": mlen(48), "dirs": 8, "steeple": True, "mat_body": tuscan, "mat_stripe": pal["gold_trim"]}
    S["egen_"] = {"kind": "electric_box", "veh_len": 46, "length": mlen(46), "dirs": 8, "steeple": True, "mat_body": green_forest, "mat_stripe": pal["brass"]}

    S["e1170"] = {"kind": "electric_box", "veh_len": 49, "length": mlen(49), "dirs": 8, "mat_body": green_forest, "mat_stripe": cream, "pantos": 1}
    S["ee18_"] = {"kind": "electric_box", "veh_len": 73, "length": mlen(73), "dirs": 8, "mat_body": blue_steel, "mat_stripe": silver_body, "pantos": 2}
    S["eae8a"] = {"kind": "electric_box", "veh_len": 62, "length": mlen(62), "dirs": 8, "mat_body": green_forest, "mat_stripe": silver_body, "pantos": 1}
    S["eae8b"] = {"kind": "electric_box", "veh_len": 62, "length": mlen(62), "dirs": 8, "mat_body": green_forest, "mat_stripe": silver_body, "pantos": 1}
    S["ee44_"] = {"kind": "electric_box", "veh_len": 87, "length": mlen(87), "dirs": 8, "european": False, "mat_body": pal["iron"], "mat_stripe": pal["gold_trim"], "pantos": 2}
    S["ee60c"] = {"kind": "electric_box", "veh_len": 92, "length": mlen(92), "dirs": 8, "european": False, "modern": True, "mat_body": silver_body, "mat_stripe": red_bright, "pantos": 2}
    S["ec111"] = {"kind": "electric_box", "veh_len": 75, "length": mlen(75), "dirs": 8, "modern": True, "mat_body": cream, "mat_stripe": blue_steel, "pantos": 2}
    S["e656a"] = {"kind": "electric_box", "veh_len": 44, "length": mlen(44), "dirs": 8, "modern": True, "mat_body": teal_j3a, "mat_stripe": white_clean, "pantos": 1}
    S["e656b"] = {"kind": "electric_box", "veh_len": 43, "length": mlen(43), "dirs": 8, "modern": True, "mat_body": teal_j3a, "mat_stripe": white_clean, "pantos": 1}
    S["e412_"] = {"kind": "electric_box", "veh_len": 93, "length": mlen(93), "dirs": 8, "modern": True, "mat_body": teal_j3a, "mat_stripe": white_clean, "pantos": 2}

    # High-Speed Electrics & Mag-Lev
    S["eshin"] = {"kind": "high_speed", "veh_len": 100, "length": mlen(100), "dirs": 8, "mat_body": white_clean, "mat_stripe": blue_royal, "mat_nose": white_clean, "nose_len": 3.8}
    S["etgv_"] = {"kind": "high_speed", "veh_len": 106, "length": mlen(106), "dirs": 8, "mat_body": orange_tgv, "mat_stripe": white_clean, "mat_nose": orange_tgv, "nose_len": 4.8}
    S["etgvx"] = {"kind": "high_speed", "veh_len": 106, "length": mlen(106), "dirs": 8, "mat_body": silver_body, "mat_stripe": blue_royal, "mat_nose": blue_royal, "nose_len": 4.8}
    S["ethal"] = {"kind": "high_speed", "veh_len": 94, "length": mlen(94), "dirs": 8, "mat_body": burgundy, "mat_stripe": silver_body, "mat_nose": burgundy, "nose_len": 4.5}
    S["euro_"] = {"kind": "high_speed", "veh_len": 107, "length": mlen(107), "dirs": 8, "mat_body": white_clean, "mat_stripe": pal["blue_dark"], "mat_nose": yellow_warn, "nose_len": 4.8}
    S["emag_"] = {"kind": "high_speed", "veh_len": 99, "length": mlen(99), "dirs": 8, "maglev": True, "mat_body": blue_royal, "mat_stripe": white_clean, "mat_nose": blue_royal, "nose_len": 5.0}

    # =========================================================================
    # 5. PASSENGER, DINING, MAIL, COMMUTER & CABOOSE WAGONS
    # =========================================================================
    S["fpas0"] = {"kind": "stagecoach", "veh_len": 49, "length": mlen(49), "dirs": 4, "mat_body": pal["blue_dark"], "mat_roof": cream}
    S["fpas1"] = {"kind": "coach", "veh_len": 53, "length": mlen(53), "dirs": 4, "era": 1, "width": 2.84, "height": 1.90, "mat_body": pal["blue_coach"], "mat_roof": pal["roof_blue"], "mat_trim": pal["gold_trim"]}
    S["fpas2"] = {"kind": "coach", "veh_len": 85, "length": mlen(85), "dirs": 4, "era": 2, "width": 2.88, "height": 2.02, "mat_body": pal["blue_coach"], "mat_roof": pal["roof_blue"], "mat_trim": pal["gold_trim"]}
    S["fpas3"] = {"kind": "coach", "veh_len": 104, "length": mlen(104), "dirs": 4, "era": 3, "width": 2.92, "height": 2.08, "mat_body": blue_garter, "mat_roof": silver_body, "mat_trim": silver_body}
    S["fpas4"] = {"kind": "coach", "veh_len": 104, "length": mlen(104), "dirs": 8, "era": 4, "width": 2.94, "height": 2.22, "mat_body": silver_body, "mat_roof": pal["roof_blue"], "mat_trim": blue_royal}

    S["fdin1"] = {"kind": "coach", "veh_len": 53, "length": mlen(53), "dirs": 4, "era": 1, "width": 2.84, "height": 1.92, "mat_body": pal["blue_coach"], "mat_roof": pal["roof_blue"], "mat_trim": yellow_warn}
    S["fdin2"] = {"kind": "coach", "veh_len": 70, "length": mlen(70), "dirs": 4, "era": 2, "width": 2.88, "height": 2.02, "mat_body": pal["blue_dark"], "mat_roof": pal["roof_blue"], "mat_trim": yellow_warn}
    S["fdin3"] = {"kind": "coach", "veh_len": 104, "length": mlen(104), "dirs": 4, "era": 3, "width": 2.92, "height": 2.10, "mat_body": blue_garter, "mat_roof": silver_body, "mat_trim": yellow_warn}

    S["fmal1"] = {"kind": "coach", "veh_len": 54, "length": mlen(54), "dirs": 4, "era": 1, "width": 2.82, "height": 1.92, "mat_body": cream, "mat_roof": pal["roof_dark"], "mat_trim": pal["blue_dark"]}
    S["fmal2"] = {"kind": "coach", "veh_len": 85, "length": mlen(85), "dirs": 4, "era": 2, "width": 2.86, "height": 2.02, "mat_body": white_clean, "mat_roof": pal["roof_dark"], "mat_trim": pal["blue_dark"]}
    S["fmal3"] = {"kind": "coach", "veh_len": 102, "length": mlen(102), "dirs": 4, "era": 3, "width": 2.90, "height": 2.08, "mat_body": white_clean, "mat_roof": silver_body, "mat_trim": red_bright}

    S["fmetb"] = {"kind": "coach", "veh_len": 82, "length": mlen(82), "dirs": 4, "era": 3, "width": 2.92, "height": 2.04, "mat_body": silver_body, "mat_roof": graphite, "mat_trim": blue_royal}
    S["fmetg"] = {"kind": "coach", "veh_len": 82, "length": mlen(82), "dirs": 4, "era": 3, "width": 2.92, "height": 2.04, "mat_body": silver_body, "mat_roof": graphite, "mat_trim": green_emerald}
    S["fmetr"] = {"kind": "coach", "veh_len": 82, "length": mlen(82), "dirs": 4, "era": 3, "width": 2.92, "height": 2.04, "mat_body": silver_body, "mat_roof": graphite, "mat_trim": red_bright}
    S["fmety"] = {"kind": "coach", "veh_len": 82, "length": mlen(82), "dirs": 4, "era": 3, "width": 2.92, "height": 2.04, "mat_body": silver_body, "mat_roof": graphite, "mat_trim": yellow_warn}
    S["ftroo"] = {"kind": "coach", "veh_len": 92, "length": mlen(92), "dirs": 4, "era": 2, "width": 2.88, "height": 2.06, "mat_body": olive_mil, "mat_roof": pal["roof_dark"], "mat_trim": tan_sand}
    S["fcab1"] = {"kind": "caboose", "veh_len": 55, "length": mlen(55), "dirs": 8, "mat_body": pal["caboose_red"]}

    # =========================================================================
    # 6. HOPPER WAGONS (Coal, Iron Ore, Gravel, Bauxite, Grain)
    # =========================================================================
    S["fcoa2"] = {"kind": "hopper", "veh_len": 48, "length": mlen(48), "dirs": 4, "width": 2.76, "wall_h": 1.46, "mound_h": 0.86, "mat_body": pal["grey_hopper"], "mat_load": pal["coal"], "seed": 11}
    S["fcoal"] = {"kind": "hopper", "veh_len": 61, "length": mlen(61), "dirs": 4, "width": 2.84, "wall_h": 1.62, "mound_h": 0.90, "mat_body": pal["grey_light"], "mat_load": pal["coal"], "seed": 19}
    S["fore2"] = {"kind": "hopper", "veh_len": 31, "length": mlen(31), "dirs": 4, "width": 2.72, "wall_h": 1.56, "mound_h": 0.72, "mat_body": tan_sand, "mat_load": pal["iron_ore"], "seed": 23}
    S["fore_"] = {"kind": "hopper", "veh_len": 39, "length": mlen(39), "dirs": 4, "width": 2.80, "wall_h": 1.68, "mound_h": 0.78, "mat_body": cream, "mat_load": pal["iron_ore"], "seed": 29}
    S["fgrv2"] = {"kind": "hopper", "veh_len": 49, "length": mlen(49), "dirs": 4, "width": 2.76, "wall_h": 1.38, "mound_h": 0.80, "mat_body": pal["caboose_red"], "mat_load": pal["gravel"], "seed": 31}
    S["fgrav"] = {"kind": "hopper", "veh_len": 63, "length": mlen(63), "dirs": 4, "width": 2.84, "wall_h": 1.54, "mound_h": 0.84, "mat_body": pal["orange_flat"], "mat_load": pal["gravel"], "seed": 37}
    S["fbaux"] = {"kind": "hopper", "veh_len": 63, "length": mlen(63), "dirs": 4, "width": 2.84, "wall_h": 1.58, "mound_h": 0.82, "mat_body": blue_steel, "mat_load": pal["bauxite"], "seed": 41}
    S["fgrn2"] = {"kind": "hopper", "veh_len": 41, "length": mlen(41), "dirs": 4, "width": 2.74, "wall_h": 1.62, "mound_h": 0.74, "mat_body": green_olive, "mat_load": pal["grain"], "lumps": False, "seed": 43}
    S["fgrai"] = {"kind": "hopper", "veh_len": 52, "length": mlen(52), "dirs": 4, "width": 2.82, "wall_h": 1.78, "mound_h": 0.78, "mat_body": green_forest, "mat_load": pal["grain"], "lumps": False, "seed": 47}

    # =========================================================================
    # 7. GOODS, BOXCARS, REEFERS & CATTLE CARS
    # =========================================================================
    S["fgud1"] = {"kind": "goods_crate", "veh_len": 60, "length": mlen(60), "dirs": 4, "width": 2.82, "mat_deck": pal["orange_flat"], "mat_crate": pal["wood_crate"], "mat_brace": pal["wood_dark"]}
    S["fgud3"] = {"kind": "goods_crate", "veh_len": 74, "length": mlen(74), "dirs": 4, "width": 2.88, "mat_deck": pal["orange_flat"], "mat_crate": pal["wood_lumber"], "mat_brace": brown_box}
    S["fcatt"] = {"kind": "cattle", "veh_len": 46, "length": mlen(46), "dirs": 4, "mat_body": yellow_cattle}

    def box(veh_len, mat_body, **kw):
        d = {"kind": "boxcar", "veh_len": veh_len, "length": mlen(veh_len), "dirs": 4, "mat_body": mat_body}
        d.update(kw)
        return d

    S["ffod1"] = box(51, orange_board, mat_roof=pal["roof_dark"], reefer=True)
    S["ffod3"] = box(63, orange_board, mat_roof=silver_body, mat_stripe=cream, reefer=True)
    S["fcot2"] = box(56, blue_board, mat_roof=silver_body, mat_stripe=white_clean)
    S["fcott"] = box(73, blue_board, mat_roof=silver_body, mat_stripe=white_clean)
    S["fwoo2"] = box(58, pal["grey_light"], mat_roof=pal["roof_dark"])
    S["fwool"] = box(74, silver_body, mat_roof=graphite, mat_stripe=cream)
    S["fpap2"] = box(47, green_board, mat_roof=pal["roof_dark"], mat_stripe=white_clean)
    S["fpapr"] = box(60, green_board, mat_roof=silver_body, mat_stripe=white_clean)
    S["fcof2"] = box(57, brown_dark, mat_roof=pal["roof_dark"], mat_stripe=red_bright)
    S["fcoff"] = box(73, brown_box, mat_roof=pal["roof_dark"], mat_stripe=red_bright)
    S["fsug2"] = box(43, cream_board, mat_roof=pal["roof_dark"], mat_stripe=brown_box)
    S["fsugr"] = box(56, white_board, mat_roof=silver_body, mat_stripe=tan_sand)
    S["fpro2"] = box(50, pal["wood_crate"], mat_roof=pal["roof_dark"], reefer=True)
    S["fprod"] = box(62, brown_box, mat_roof=silver_body, mat_stripe=yellow_warn, reefer=True)
    S["falco"] = box(62, tan_sand, mat_roof=pal["roof_dark"], mat_stripe=burgundy)
    S["falum"] = box(62, brown_box, mat_roof=silver_body, mat_stripe=silver_body)
    S["frubb"] = {"kind": "flat_cargo", "veh_len": 52, "length": mlen(52), "dirs": 4, "cargo_type": "rubber_vats", "mat_deck": pal["red_american"], "mat_vat": white_clean}
    S["ftire"] = {"kind": "flat_cargo", "veh_len": 61, "length": mlen(61), "dirs": 4, "cargo_type": "tires", "mat_deck": orange_daylight, "mat_wall": orange_daylight}
    S["fmun_"] = box(78, olive_mil, mat_roof=pal["roof_dark"], mat_stripe=yellow_warn)

    # =========================================================================
    # 8. TANK CARS (Oil, Chemical, Diesel, Waste/Hazmat, Milk)
    # =========================================================================
    S["foil1"] = {"kind": "tank", "veh_len": 37, "length": mlen(37), "dirs": 4, "mat_tank": amber_tank}
    S["foil3"] = {"kind": "tank", "veh_len": 61, "length": mlen(61), "dirs": 4, "mat_tank": amber_tank, "mat_stripe": pal["iron"]}
    S["fchem"] = {"kind": "tank", "veh_len": 62, "length": mlen(62), "dirs": 4, "mat_tank": blue_chem, "mat_stripe": pal["iron"]}
    S["fdie2"] = {"kind": "tank", "veh_len": 48, "length": mlen(48), "dirs": 4, "mat_tank": pal["grey_light"]}
    S["fdies"] = {"kind": "tank", "veh_len": 62, "length": mlen(62), "dirs": 4, "mat_tank": silver_body, "mat_stripe": graphite}
    S["fhazd"] = {"kind": "tank", "veh_len": 47, "length": mlen(47), "dirs": 4, "mat_tank": white_clean, "mat_stripe": orange_daylight}
    S["fmlk1"] = {"kind": "tank", "veh_len": 39, "length": mlen(39), "dirs": 4, "milk_vats": True, "mat_tank": pal["wood_crate"]}
    S["fmlk3"] = {"kind": "tank", "veh_len": 62, "length": mlen(62), "dirs": 4, "mat_tank": silver_body, "mat_stripe": white_clean}

    # =========================================================================
    # 9. FLATCARS & SPECIALTY WAGONS (Logs, Lumber, Pulpwood, Steel, Cement, Auto, Weapons, Uranium, Fert)
    # =========================================================================
    S["flog2"] = {"kind": "flat_cargo", "veh_len": 41, "length": mlen(41), "dirs": 4, "cargo_type": "logs", "seed": 51}
    S["flogs"] = {"kind": "flat_cargo", "veh_len": 60, "length": mlen(60), "dirs": 8, "cargo_type": "logs", "seed": 59}
    S["flum2"] = {"kind": "flat_cargo", "veh_len": 43, "length": mlen(43), "dirs": 4, "cargo_type": "lumber", "mat_deck": brown_box}
    S["flumb"] = {"kind": "flat_cargo", "veh_len": 73, "length": mlen(73), "dirs": 4, "cargo_type": "lumber", "mat_deck": brown_box}
    S["fpul2"] = {"kind": "flat_cargo", "veh_len": 51, "length": mlen(51), "dirs": 4, "cargo_type": "pulpwood", "mat_bh": brown_box}
    S["fpulp"] = {"kind": "flat_cargo", "veh_len": 75, "length": mlen(75), "dirs": 4, "cargo_type": "pulpwood", "mat_bh": pal["caboose_red"]}
    S["fste2"] = {"kind": "flat_cargo", "veh_len": 46, "length": mlen(46), "dirs": 4, "cargo_type": "steel", "mat_deck": pal["dark_steel"]}
    S["fstel"] = {"kind": "flat_cargo", "veh_len": 60, "length": mlen(60), "dirs": 4, "cargo_type": "steel", "mat_deck": pal["dark_steel"]}
    S["fcemt"] = {"kind": "flat_cargo", "veh_len": 39, "length": mlen(39), "dirs": 4, "cargo_type": "cement", "mat_silo": white_clean}
    S["fauto"] = {"kind": "flat_cargo", "veh_len": 74, "length": mlen(74), "dirs": 8, "cargo_type": "auto", "mat_rack": yellow_warn, "mat_deck": yellow_warn}
    S["fweap"] = {"kind": "flat_cargo", "veh_len": 73, "length": mlen(73), "dirs": 8, "cargo_type": "weapons", "mat_deck": olive_mil, "mat_olive": olive_mil}
    S["furan"] = {"kind": "flat_cargo", "veh_len": 39, "length": mlen(39), "dirs": 4, "cargo_type": "uranium", "mat_cask": white_clean}
    S["ffert"] = {"kind": "flat_cargo", "veh_len": 46, "length": mlen(46), "dirs": 8, "cargo_type": "fert", "mat_bin": cream}

    return S
