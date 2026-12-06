"""
game/levels.py
All 40 level definitions for Rigged, as plain data. Every level is a
single screen (0-1000 x 0-700) and leans on a small, reusable set of
"trick" primitives that game/play.py knows how to run:

  platforms          - solid, always-drawn floor/platform rects
  collapsing         - platforms that crumble a beat after being stood on
  spike_triggers     - invisible trigger zone -> a spike telegraphs a rise
                        over `delay` seconds, lethal only once mostly risen
  reverse_zone        - a single tinted rect that negates left/right input
  invisible_platforms - solid rects drawn with a very low-alpha hint only
  decoy_spikes        - a static, always-visible spike patch, lethal on
                        touch from the moment the level starts (no zone,
                        no telegraph -- unlike spike_triggers it doesn't
                        need one, since you can already see it)
  ceiling_drop         - a trigger column that arms a descending block over
                          a corridor; lethal only once mostly dropped, then
                          it retracts and re-arms, so no level can soft-lock
  goal / goal_alt       - the real door, hidden until the player gets within
                           `goal_trigger_dist` of it, plus a decoy door drawn
                           in the meantime so a single continuous corridor
                           reveals the truth right as you reach it
  saws                 - static circular blades, lethal on touch, forever
  saw_patrols           - a blade that oscillates along one axis on a
                           steady, fully predictable timer (not physics --
                           a triangle wave, so its position at any elapsed
                           time can be computed exactly, which is what the
                           fairness simulation relies on)
  blink_platforms       - a platform that is only solid during the "on"
                           half of an on/off timer, with a brief color
                           warning just before it turns off
  shuttle_platforms      - a solid, walkable platform that oscillates along
                            one axis on the same triangle-wave timer as
                            saw_patrols. A horizontal (axis="x") shuttle is
                            NOT a conveyor -- standing still on it does not
                            carry you, so crossing one means land, then
                            jump off again. A vertical (axis="y") shuttle
                            DOES carry you (an incidental effect of normal
                            gravity/collision each frame), so it's ridden
                            by standing still while it lifts you.
  wind_zones             - a rect that adds constant extra horizontal
                            velocity to the player, but only while airborne
                            -- it never affects normal ground walking, only
                            bends the arc of a jump that passes through it
  theme                 - optional (bg_color, floor_color) override for
                           levels 11-40, purely cosmetic

Geometry is kept deliberately conservative throughout (gaps well inside a
full jump's reach, every hazard telegraphed for well over its lethal
threshold, every timed hazard's period long relative to the crossing it
guards) because there is no way to interactively playtest pygame in the
environment this was authored in -- fairness was designed in, and then
checked with a headless physics simulation, rather than tuned by feel.

No assets, code, art, or level layouts were copied from any commercial
game. Saws, blinking floors, and patrol hazards are generic conventions
of the trick-platformer genre, implemented here from scratch.
"""

LEVELS = [
    # ---- Chapter 1: five levels that are complex and uncertain from the
    # very first one -- gaps/ledges PLUS real hazards from level 1 onward,
    # of two kinds: decoy_spikes are visible, static, and lethal from the
    # instant the level loads (what you see is exactly what it is -- jump
    # it or die), while spike_triggers are invisible until stepped near,
    # then telegraph a rise over `delay` seconds and only turn lethal once
    # mostly risen -- so that one is reactable (jump the instant you see
    # it start), never a blind instant-kill, even though you can't predict
    # exactly where one will be the first time through. This is wholly
    # original geometry --
    # no layout traced from any reference image or other game. theme
    # colors (dark olive-brown bg, lighter warm-tan floor) give the
    # chapter a single consistent wash, the same way every chapter in
    # this genre reads as one palette.
    {
        "name": "Open Ground",
        "hint": "Move / jump with arrows, A-D or space. Not everything on this floor is safe.",
        "start": (60, 560),
        "theme": ((138, 103, 15), (237, 166, 94)),
        "platforms": [(0, 610, 1000, 50)],
        # A visible static spike patch first -- plainly in view, still
        # lethal, so the lesson is immediate: every spiky shape here means
        # business. Then a second one, and a hidden spike_trigger well
        # before the door. Long runway from trigger to spike (250px vs. a
        # 0.4s delay) means it's fully risen -- not a frame-perfect ambush
        # -- by the time you reach it; verified with a headless sim:
        # walking straight through any of the three dies, jumping each in
        # turn clears all of them.
        "decoy_spikes": [(150, 588, 70, 22), (650, 590, 60, 20)],
        "spike_triggers": [
            {"zone": (250, 560, 40, 50), "spike": (500, 576, 34, 34), "delay": 0.4},
        ],
        "goal": (900, 530, 50, 80),
    },
    {
        "name": "First Gap",
        "hint": "A real gap now -- and the far side isn't done with you either.",
        "start": (60, 560),
        "theme": ((138, 103, 15), (237, 166, 94)),
        # 175px gap (a plain jump's max reach is ~198px) -- jump window
        # verified ~60px / 0.19s wide with a headless sim, so it takes a
        # real jump but isn't frame-perfect.
        "platforms": [(0, 610, 380, 50), (555, 610, 445, 50)],
        # A visible static spike patch before the gap -- jump it, then
        # the real gap, then the far side still isn't done with you.
        "decoy_spikes": [(200, 588, 70, 22)],
        # Shorter runway this time (80px/0.4s) -- the spike is still
        # rising as you arrive, so it reads as a surprise, not a static
        # obstacle. Verified: dies if you walk straight in; any jump
        # launched before you'd reach it clears cleanly.
        "spike_triggers": [
            {"zone": (620, 560, 30, 50), "spike": (700, 576, 34, 34), "delay": 0.4},
        ],
        "goal": (900, 530, 50, 80),
    },
    {
        "name": "Low Step",
        "hint": "Down into the notch, across, then up -- then one more surprise.",
        "start": (60, 560),
        "theme": ((138, 103, 15), (237, 166, 94)),
        # Now a real gap on both sides of the lower notch (90px each),
        # not a flush step -- verified clearable with a headless sim.
        "platforms": [(0, 610, 220, 50), (310, 680, 170, 20), (570, 610, 430, 50)],
        # A static spike patch on the near side of the notch platform,
        # between the two real gaps -- sized and placed to leave a
        # comfortable landing margin on the far side after the first
        # gap jump (unlike a solid hurdle, a lethal one needs real room
        # either side of wherever a jump naturally lands).
        "decoy_spikes": [(310, 662, 70, 18)],
        "spike_triggers": [
            {"zone": (650, 560, 30, 50), "spike": (730, 576, 34, 34), "delay": 0.4},
        ],
        "goal": (900, 530, 50, 80),
    },
    {
        "name": "Stair Up",
        "hint": "Two ledges up, then an easy drop back down -- don't relax yet.",
        "start": (60, 560),
        "theme": ((138, 103, 15), (237, 166, 94)),
        # Two chained 90px-gap/90px-rise jumps (each individually
        # verified fair, same margin as the first), then a forgiving
        # drop back to the floor. No decoy on the final platform -- the
        # fixed jump has no short-hop, so the drop from platform 3
        # always lands right in the middle of this 170px platform
        # (verified via sim), leaving no room either side of a static
        # hazard that a jump wouldn't just carry past safely anyway.
        # The chained jumps are already this chapter's hardest timing
        # test, so this one stays a breather by design.
        "platforms": [
            (0, 610, 200, 50),
            (290, 520, 180, 30),
            (560, 430, 170, 30),
            (830, 610, 170, 50),
        ],
        "goal": (900, 530, 50, 80),
    },
    {
        "name": "High Ledge",
        "hint": "Bigger jump, bigger ledge -- and the chapter saves one more trick for last.",
        "start": (60, 560),
        "theme": ((138, 103, 15), (237, 166, 94)),
        # 160px flat gap (close to max reach) into a 120px/95px rise to
        # the final ledge -- the hardest combo in the chapter, and still
        # verified clearable (~80px jump window on the flat gap). No
        # decoy on the first platform -- it's only 240px wide, and
        # clearing the gap already takes a jump launched close to its
        # edge; any jump leaves this platform entirely (no short-hop),
        # so a static hazard anywhere on it either gets walked into with
        # no time to react or forces an early jump that can't also carry
        # across the gap afterward (verified via sim). The chapter
        # already asks for its hardest jump here; this platform stays a
        # clean runway into it.
        "platforms": [(0, 610, 240, 50), (400, 610, 260, 50), (780, 515, 220, 30)],
        "spike_triggers": [
            {"zone": (430, 560, 30, 50), "spike": (510, 576, 34, 34), "delay": 0.4},
        ],
        "goal": (900, 435, 50, 80),
    },
    {
        "name": "First Steps",
        "hint": "Arrow keys / A-D to move, Space or Up to jump. Reach the door.",
        "start": (60, 560),
        "platforms": [(0, 610, 300, 50), (420, 560, 160, 20), (660, 610, 340, 50)],
        "goal": (900, 530, 50, 80),
    },
    {
        "name": "Crumbling Floor",
        "hint": "These platforms crumble a beat after you land -- keep moving.",
        "start": (60, 560),
        "platforms": [(0, 610, 140, 50), (820, 610, 180, 50)],
        "collapsing": [(180, 610, 120, 30), (330, 610, 120, 30), (480, 610, 120, 30), (630, 610, 120, 30)],
        "goal": (900, 530, 50, 80),
    },
    {
        "name": "Hidden Spikes",
        "hint": "The floor looks completely safe. It isn't always.",
        "start": (60, 560),
        "platforms": [(0, 610, 1000, 50)],
        "spike_triggers": [
            {"zone": (330, 610, 20, 50), "spike": (520, 610, 36, 26), "delay": 1.1},
            {"zone": (650, 610, 20, 50), "spike": (800, 610, 36, 26), "delay": 0.9},
        ],
        "goal": (900, 530, 50, 80),
    },
    {
        "name": "Reverse Controls",
        "hint": "The tinted zone reverses left and right. Get a feel for it on solid ground first.",
        "start": (60, 560),
        "platforms": [(0, 610, 260, 50), (380, 610, 120, 30), (620, 610, 380, 50)],
        # Starts 60px before platform 1 ends, so there's a short stretch of
        # solid ground to feel out the reversed controls before the first
        # jump commits you. Ends 40px into platform 3's solid ground, so
        # control reverts to normal while standing still, never mid-air --
        # both gaps (260-380 and 500-620, each well under a full jump's
        # ~198px reach) are now fully inside the zone, so the reversal can
        # never flip mid-flight over a gap.
        "reverse_zone": (200, 480, 460, 180),
        "goal": (900, 530, 50, 80),
    },
    {
        "name": "The Fake Door",
        "hint": "That door looks real. Get close and see.",
        "start": (60, 560),
        "platforms": [(0, 610, 1000, 50)],
        "goal": (460, 530, 50, 80),
        "goal_alt": (900, 530, 50, 80),
        "goal_trigger_dist": 100,
    },
    {
        "name": "Invisible Platform",
        "hint": "That gap looks impossible. Look closer -- or just trust it.",
        "start": (60, 560),
        "platforms": [(0, 610, 260, 50), (820, 610, 180, 50)],
        "invisible_platforms": [(390, 610, 260, 30)],
        "goal": (900, 530, 50, 80),
    },
    {
        "name": "Fake Spikes",
        "hint": "If it looks like a spike, it is one. Jump it.",
        "start": (60, 560),
        "platforms": [(0, 610, 1000, 50)],
        # Flush with the floor's top surface (584 = 610 - 26), matching the
        # chapter-1 convention -- the old y=610 buried this entirely inside
        # the solid ground, below the player's feet, so it could never
        # actually register a touch (that was the whole bug: lethal in code,
        # unreachable in practice). A single flat platform with no gaps
        # either side gives huge margin for the jump that clears it --
        # verified with a headless sim: any launch from roughly x=345-390
        # clears the full 120px patch with room to spare.
        "decoy_spikes": [(430, 584, 120, 26)],
        "goal": (900, 530, 50, 80),
    },
    {
        "name": "Ceiling Drop",
        "hint": "Something up there is listening for footsteps. Sprint the corridor.",
        "start": (60, 560),
        "platforms": [(0, 610, 1000, 50)],
        "ceiling_drop": {
            "zone": (300, 560, 20, 100),
            "block_x": 450, "block_w": 70,
            "drop_duration": 1.0, "hold_duration": 0.3, "retract_duration": 1.0,
            "lethal_from": 0.8,
        },
        "goal": (900, 530, 50, 80),
    },
    {
        "name": "Illusory Gap",
        "hint": "That pit might not be a pit at all.",
        "start": (60, 560),
        "platforms": [(0, 610, 340, 50), (560, 610, 440, 50)],
        "illusory_gaps": [(340, 610, 220, 50)],
        "goal": (900, 530, 50, 80),
    },
    {
        "name": "Final Gauntlet",
        "hint": "Everything you've learned, back to back. Good luck.",
        "start": (60, 560),
        "platforms": [(0, 610, 160, 50), (400, 610, 140, 50), (540, 610, 460, 50)],
        "invisible_platforms": [(220, 610, 140, 30)],
        # Flush with the floor (584 = 610 - 26) -- same fix as the chapter-1
        # decoys; y=610 buried it entirely below standing height, so it
        # never registered. The long combined gap before this platform is
        # already crossed by one full jump, so there's still a wide
        # single-jump window that clears this real hazard too -- verified
        # with a headless sim (roughly x=315-380 all work).
        "decoy_spikes": [(420, 584, 100, 26)],
        "ceiling_drop": {
            "zone": (560, 560, 20, 100),
            "block_x": 650, "block_w": 70,
            "drop_duration": 1.0, "hold_duration": 0.3, "retract_duration": 1.0,
            "lethal_from": 0.8,
        },
        "goal": (700, 530, 50, 80),
        "goal_alt": (900, 530, 50, 80),
        "goal_trigger_dist": 90,
    },
    {
        "name": "Saw Line",
        "hint": "Round blades don't telegraph anything. Touch one, you're done -- so jump.",
        "start": (60, 560),
        "theme": ((214, 150, 150), (70, 35, 35)),
        "platforms": [(0, 610, 1000, 50)],
        "saws": [{"center": (300, 586), "radius": 24}, {"center": (550, 586), "radius": 24},
                 {"center": (800, 586), "radius": 24}],
        "goal": (900, 530, 50, 80),
    },
    {
        "name": "Patrol",
        "hint": "That blade won't sit still. Watch its rhythm, then run past.",
        "start": (60, 560),
        "theme": ((230, 165, 90), (80, 50, 20)),
        "platforms": [(0, 610, 1000, 50)],
        "saw_patrols": [{"center": (500, 586), "radius": 24, "axis": "x", "range": 110, "speed": 150}],
        "goal": (900, 530, 50, 80),
    },
    {
        "name": "Blackout",
        "hint": "These floors blink. Catch them solid, or fall.",
        "start": (60, 560),
        "theme": ((48, 46, 64), (225, 225, 230)),
        "platforms": [(0, 610, 260, 50), (740, 610, 260, 50)],
        "blink_platforms": [
            {"rect": (260, 610, 160, 24), "on_duration": 1.4, "off_duration": 1.0, "phase": 0.0},
            {"rect": (420, 610, 160, 24), "on_duration": 1.4, "off_duration": 1.0, "phase": 0.5},
            {"rect": (580, 610, 160, 24), "on_duration": 1.4, "off_duration": 1.0, "phase": 1.0},
        ],
        "goal": (900, 530, 50, 80),
    },
    {
        "name": "Crumbling Blades",
        "hint": "The floor gives way. Don't stop to admire the blade on the other side.",
        "start": (60, 560),
        "theme": ((190, 170, 120), (90, 60, 30)),
        "platforms": [(0, 610, 140, 50), (670, 610, 330, 50)],
        "collapsing": [(180, 610, 120, 30), (330, 610, 120, 30), (480, 610, 120, 30)],
        "saws": [{"center": (850, 586), "radius": 18}],
        "goal": (920, 530, 50, 80),
    },
    {
        "name": "Reversed Blade",
        "hint": "Reversed again -- and this time something's waiting on the far side.",
        "start": (60, 560),
        "theme": ((150, 120, 200), (40, 30, 60)),
        "platforms": [(0, 610, 260, 50), (380, 610, 120, 30), (620, 610, 380, 50)],
        # Same layout as "Reverse Controls" (level 4) -- same fairness fix
        # applies: a grounded buffer before the first jump, and the zone
        # fully covers both gaps so control never flips mid-air over a pit.
        "reverse_zone": (200, 480, 460, 180),
        "saws": [{"center": (820, 586), "radius": 20}],
        "goal": (900, 530, 50, 80),
    },
    {
        "name": "Low Ceiling Sprint",
        "hint": "Sprint the corridor -- then don't celebrate too soon.",
        "start": (60, 560),
        "theme": ((120, 170, 190), (25, 45, 55)),
        "platforms": [(0, 610, 1000, 50)],
        "saws": [{"center": (260, 590), "radius": 20}, {"center": (700, 590), "radius": 20}],
        "ceiling_drop": {
            "zone": (330, 560, 20, 100),
            "block_x": 450, "block_w": 70,
            "drop_duration": 1.0, "hold_duration": 0.3, "retract_duration": 1.0,
            "lethal_from": 0.8,
        },
        "goal": (900, 530, 50, 80),
    },
    {
        "name": "Double Patrol",
        "hint": "Two blades, two rhythms. Learn both before you run the gauntlet.",
        "start": (60, 560),
        "theme": ((200, 110, 140), (60, 20, 35)),
        "platforms": [(0, 610, 1000, 50)],
        "saw_patrols": [
            {"center": (420, 586), "radius": 22, "axis": "x", "range": 90, "speed": 140},
            {"center": (720, 586), "radius": 22, "axis": "x", "range": 90, "speed": 160, "phase": 0.6},
        ],
        "goal": (900, 530, 50, 80),
    },
    {
        "name": "Vanishing Floor",
        "hint": "Everything here is exactly what it looks like. Time the floor, not the spikes.",
        "start": (60, 560),
        "theme": ((70, 70, 90), (210, 210, 220)),
        "platforms": [(0, 610, 220, 50), (820, 610, 180, 50)],
        # Flush with the floor (584 = 610 - 26) and shifted right from its
        # old x=120 -- that was close enough to spawn that the jump needed
        # to clear it had no room to also gain height before reaching it
        # (verified with a headless sim: zero working jump schedules at the
        # old position, for any launch point or timing). At x=180-220 there's
        # a real spawn-to-decoy runway to launch from, and the same jump
        # that clears it carries on into the blink-platform crossing --
        # verified with a sim: pause to read the blink rhythm, jump around
        # x=112-140, then a second jump around x=570-700 clears the level.
        "decoy_spikes": [(180, 584, 40, 26)],
        "blink_platforms": [
            {"rect": (220, 610, 150, 24), "on_duration": 1.3, "off_duration": 0.9, "phase": 0.0},
            {"rect": (370, 610, 150, 24), "on_duration": 1.3, "off_duration": 0.9, "phase": 0.4},
            {"rect": (520, 610, 150, 24), "on_duration": 1.3, "off_duration": 0.9, "phase": 0.8},
        ],
        "goal": (900, 530, 50, 80),
    },
    {
        "name": "Mirror Door",
        "hint": "Left is right in there. And the real door isn't where you think.",
        "start": (60, 560),
        "theme": ((110, 150, 110), (30, 45, 25)),
        "platforms": [(0, 610, 1000, 50)],
        "reverse_zone": (200, 480, 180, 180),
        "saws": [{"center": (420, 590), "radius": 20}],
        "goal": (460, 530, 50, 80),
        "goal_alt": (900, 530, 50, 80),
        "goal_trigger_dist": 100,
    },
    {
        "name": "The Reckoning",
        "hint": "Everything you've learned, back to back. This time there's nowhere left to hide it.",
        "start": (60, 560),
        "theme": ((26, 20, 26), (70, 64, 78)),
        "platforms": [(0, 610, 160, 50), (400, 610, 140, 50), (540, 610, 460, 50)],
        "invisible_platforms": [(220, 610, 140, 30)],
        # Same fix and same layout as "Final Gauntlet" -- flush with the
        # floor (584 = 610 - 26) instead of buried in it, with the same
        # wide single-jump window verified by sim (roughly x=315-380).
        "decoy_spikes": [(420, 584, 100, 26)],
        "ceiling_drop": {
            "zone": (560, 560, 20, 100),
            "block_x": 650, "block_w": 70,
            "drop_duration": 1.0, "hold_duration": 0.3, "retract_duration": 1.0,
            "lethal_from": 0.8,
        },
        "goal": (700, 530, 50, 80),
        "goal_alt": (900, 530, 50, 80),
        "goal_trigger_dist": 90,
    },
    {
        "name": "Stepping Stones",
        "hint": "No single leap crosses this pit. Small, steady hops -- rhythm over speed.",
        "start": (60, 560),
        "theme": ((90, 180, 175), (20, 55, 50)),
        "platforms": [
            (0, 610, 200, 50),
            (270, 610, 50, 30),
            (390, 610, 50, 30),
            (510, 610, 50, 30),
            (630, 610, 50, 30),
            (750, 610, 50, 30),
            (870, 610, 130, 50),
        ],
        "goal": (920, 530, 50, 80),
    },
    # ---- 27: teaches shuttle_platforms in isolation -- proven geometry
    # from the design sweep (first jump window ~0.15-0.3s+, second jump
    # window ~0.2s wide), nothing else going on so the new trick reads
    # clearly on its own, the same way "First Steps" (6) and "Patrol"
    # (17) introduced their tricks alone before anything was combined
    # with them.
    {
        "name": "Moving Ground",
        "hint": "That platform doesn't sit still. Land on it, then jump again.",
        "start": (60, 560),
        "theme": ((40, 60, 90), (190, 210, 230)),
        "platforms": [(0, 610, 200, 50), (650, 610, 350, 50)],
        "shuttle_platforms": [
            {"rect": (300, 610, 100, 30), "axis": "x", "range": 60, "speed": 80, "phase": 0.0},
        ],
        "goal": (900, 530, 50, 80),
    },

    # ---- 28: teaches wind_zones in isolation -- a gap that's an easy
    # single jump in still air, now fought by a steady headwind the
    # whole way across, so the same jump needs to be held through to
    # commit (letting go mid-air costs you ground you can't get back).
    {
        "name": "Headwind",
        "hint": "Feel that? Keep holding through it -- don't let go mid-air.",
        "start": (60, 560),
        "theme": ((70, 50, 40), (220, 180, 140)),
        "platforms": [(0, 610, 340, 50), (460, 610, 540, 50)],
        "wind_zones": [{"rect": (340, 0, 120, 700), "force": -60.0}],
        "goal": (900, 530, 50, 80),
    },

    # ---- 29: denser remix of "Patrol" (17) + "Blackout" (18) -- same
    # proven blink timings and patrol speed/range as those two levels
    # (patrols sit on a continuous floor exactly like "Double Patrol",
    # the blink tiles are contiguous exactly like "Blackout"), just
    # chained one after the other instead of appearing alone.
    {
        "name": "Double Trouble",
        "hint": "A blade with its own rhythm, then a floor that isn't always there.",
        "start": (60, 560),
        "theme": ((55, 40, 70), (205, 190, 225)),
        "platforms": [(0, 610, 730, 50), (880, 610, 120, 50)],
        "saw_patrols": [
            {"center": (280, 586), "radius": 22, "axis": "x", "range": 70, "speed": 140},
            {"center": (560, 586), "radius": 22, "axis": "x", "range": 70, "speed": 130, "phase": 0.6},
        ],
        "blink_platforms": [
            {"rect": (730, 610, 150, 24), "on_duration": 1.3, "off_duration": 0.9, "phase": 0.0},
        ],
        "goal": (900, 530, 50, 80),
    },

    # ---- 30: shuttle_platforms over a visible, always-lethal spike
    # floor instead of an abstract pit -- same shuttle geometry proven
    # in level 27, just with real stakes now: miss the platform and you
    # don't just fall, you land on the spikes.
    {
        "name": "Shuttle Over Spikes",
        "hint": "That's not a pit, it's a floor you don't want to touch. Stay on the platform.",
        "start": (60, 560),
        "theme": ((80, 20, 20), (235, 200, 160)),
        "platforms": [(0, 610, 200, 50), (650, 610, 350, 50)],
        # Sunk well below the shuttle's own travel height (610-640) so
        # standing on the shuttle never grazes it -- only a genuine miss,
        # falling past the shuttle, reaches down to it.
        "decoy_spikes": [(200, 660, 450, 26)],
        "shuttle_platforms": [
            {"rect": (300, 610, 100, 30), "axis": "x", "range": 60, "speed": 80, "phase": 0.0},
        ],
        "goal": (900, 530, 50, 80),
    },

    # ---- 31: a gap no still-air jump could ever clear, with a strong
    # tailwind doing the carrying and a saw patrol timed into the
    # middle of the crossing -- same patrol parameters as "Patrol" (17),
    # just relocated into open air over the gap it's meant to guard.
    {
        "name": "Tailwind Patrol",
        "hint": "The wind's on your side here. Watch the blade's rhythm, then trust it.",
        "start": (60, 560),
        "theme": ((30, 70, 60), (170, 220, 200)),
        "platforms": [(0, 610, 300, 50), (560, 610, 440, 50)],
        "wind_zones": [{"rect": (300, 0, 260, 700), "force": 200.0}],
        "saw_patrols": [
            {"center": (430, 586), "radius": 22, "axis": "x", "range": 90, "speed": 140},
        ],
        "goal": (900, 530, 50, 80),
    },

    # ---- 32: reverse_zone (same proven layout convention as levels
    # 9/20 -- a grounded buffer before the first jump, the zone fully
    # covering the crossing so control can't flip mid-air) now laid
    # over a shuttle-platform crossing instead of a static gap.
    #
    # Eased after real-machine playtesting found the original cut (base
    # x=420, range=70, speed=70, shuttle width=110, far platform at
    # x=780) only fair in a ~0.14s window for the first jump -- fine
    # for a scripted autopilot, too tight to actually read live while
    # also fighting reversed controls. Widened the shuttle, shrank its
    # sweep and slowed it down, and pulled the far platform in a little;
    # same crossing, same reversed-controls-over-a-moving-target idea,
    # much more reaction time either side of the jump.
    {
        "name": "Reversed Crossing",
        "hint": "Reversed again -- and the ground out there doesn't sit still either.",
        "start": (60, 560),
        "theme": ((90, 60, 110), (225, 205, 235)),
        "platforms": [(0, 610, 260, 50), (760, 610, 240, 50)],
        "reverse_zone": (200, 480, 500, 180),
        "shuttle_platforms": [
            {"rect": (400, 610, 140, 30), "axis": "x", "range": 45, "speed": 45, "phase": 0.0},
        ],
        "goal": (900, 530, 50, 80),
    },

    # ---- 33: harder remix of "Double Patrol" (22) + "Vanishing Floor"
    # (23) -- two patrol blades at different rhythms on a continuous
    # floor, then a blink crossing, all proven timings, just back to
    # back.
    {
        # Same proven floor/patrol/blink layout as "Double Trouble" (29) --
        # deliberately: this game already reuses a layout wholesale when a
        # harder chapter wants one more pass at the same test ("Final
        # Gauntlet" (15) and "The Reckoning" (25) are the same corridor on
        # purpose), and a hand-verified safe/lethal schedule is worth more
        # than inventing new, unverified geometry for its own sake.
        "name": "Blink and Blade",
        "hint": "Two blades, two rhythms, then a floor that isn't always there.",
        "start": (60, 560),
        "theme": ((60, 55, 30), (215, 200, 150)),
        "platforms": [(0, 610, 730, 50), (880, 610, 120, 50)],
        "saw_patrols": [
            {"center": (280, 586), "radius": 22, "axis": "x", "range": 70, "speed": 140},
            {"center": (560, 586), "radius": 22, "axis": "x", "range": 70, "speed": 130, "phase": 0.6},
        ],
        "blink_platforms": [
            {"rect": (730, 610, 150, 24), "on_duration": 1.3, "off_duration": 0.9, "phase": 0.0},
        ],
        "goal": (900, 530, 50, 80),
    },

    # ---- 34: first real combo of BOTH new mechanics together -- a
    # mild headwind the whole way, with a shuttle platform doing most
    # of the work bridging the gap in two comfortable hops.
    {
        "name": "The Long Crossing",
        "hint": "Headwind the whole way -- land on the platform, then jump again.",
        "start": (60, 560),
        "theme": ((35, 55, 75), (175, 205, 225)),
        "platforms": [(0, 610, 200, 50), (650, 610, 350, 50)],
        "wind_zones": [{"rect": (200, 0, 450, 700), "force": -15.0}],
        "shuttle_platforms": [
            {"rect": (300, 610, 100, 30), "axis": "x", "range": 60, "speed": 80, "phase": 0.0},
        ],
        "goal": (900, 530, 50, 80),
    },

    # ---- 35: the one shuttle orientation that genuinely carries the
    # player -- a Y-axis shuttle's own upward motion clamps the player's
    # landing position to the solid's current (already-moved) top every
    # frame via ordinary gravity (vy>0 each frame), confirmed in the
    # design sweep -- so this is a real elevator: step on at the bottom,
    # then STAND STILL (a moving platform here is not a conveyor --
    # walking while riding it carries you off its edge, same as every
    # horizontal shuttle) while it lifts you to the elevated ledge, then
    # jump the last real gap across to it. Phased to start at the very
    # bottom of its swing (flush with the start platform) so it's
    # reachable immediately, with no waiting required before the first
    # jump.
    {
        "name": "Ceiling Shuttle",
        "hint": "Step on, then hold still -- it does the climbing. Jump off once it's level.",
        "start": (60, 560),
        "theme": ((50, 50, 60), (200, 200, 215)),
        "platforms": [
            (0, 610, 220, 50),
            (560, 420, 440, 30),
        ],
        "shuttle_platforms": [
            {"rect": (330, 515, 110, 30), "axis": "y", "range": 95, "speed": 90, "phase": 1.0556},
        ],
        "goal": (930, 340, 50, 80),
    },

    # ---- 36: reverse_zone + wind_zone stacked over a fake door --
    # same fake-door convention as "The Fake Door" (10)/"Mirror Door"
    # (24): a continuous floor, the decoy door visible immediately,
    # the real one revealed only on approach. A static saw sits inside
    # the wind zone so crossing it means a real wind-affected jump, not
    # just a walk-through.
    {
        "name": "Mirror Wind",
        "hint": "Left is right, and the wind's pushing too. That door isn't the one.",
        "start": (60, 560),
        "theme": ((25, 70, 50), (190, 225, 195)),
        "platforms": [(0, 610, 1000, 50)],
        "reverse_zone": (200, 480, 260, 180),
        "wind_zones": [{"rect": (460, 0, 200, 700), "force": 60.0}],
        "saws": [{"center": (560, 586), "radius": 20}],
        "goal": (520, 530, 50, 80),
        "goal_alt": (900, 530, 50, 80),
        "goal_trigger_dist": 100,
    },

    # ---- 37: harder remix of "Vanishing Floor" (23) with a shuttle
    # platform spliced into the blink sequence -- same decoy-spike fix
    # and blink timings, one more moving piece in between.
    {
        "name": "Vanishing Shuttle",
        "hint": "The floor blinks, the platform moves, the spikes don't lie. Read all three.",
        "start": (60, 560),
        "theme": ((65, 65, 85), (215, 215, 225)),
        "platforms": [(0, 610, 220, 50), (870, 610, 130, 50)],
        "decoy_spikes": [(220, 584, 40, 26)],
        "blink_platforms": [
            {"rect": (260, 610, 140, 24), "on_duration": 1.3, "off_duration": 0.9, "phase": 0.0},
        ],
        "shuttle_platforms": [
            {"rect": (540, 610, 110, 30), "axis": "x", "range": 65, "speed": 85, "phase": 0.3},
        ],
        "goal": (920, 530, 50, 80),
    },

    # ---- 38: three mechanics at once -- wind, a saw patrol, and a
    # ceiling drop -- but laid out in SEQUENCE across the screen (like
    # every "gauntlet" level before it), never stacked on top of each
    # other, so each is still readable and reactable on its own.
    {
        "name": "Saw Current",
        "hint": "Wind, then a blade, then something from above. One thing at a time.",
        "start": (60, 560),
        "theme": ((75, 30, 30), (230, 190, 170)),
        "platforms": [(0, 610, 300, 50), (420, 610, 480, 50), (900, 610, 100, 50)],
        "wind_zones": [{"rect": (260, 0, 180, 700), "force": -70.0}],
        "saw_patrols": [
            {"center": (610, 586), "radius": 22, "axis": "x", "range": 80, "speed": 150},
        ],
        "ceiling_drop": {
            "zone": (750, 560, 20, 100),
            "block_x": 820, "block_w": 70,
            "drop_duration": 1.0, "hold_duration": 0.3, "retract_duration": 1.0,
            "lethal_from": 0.8,
        },
        "goal": (925, 530, 50, 80),
    },

    # ---- 39: everything proven so far, back to back, one level before
    # the capstone -- same philosophy as "Final Gauntlet" (15) and "The
    # Reckoning" (25): a review, not a new trick.
    {
        "name": "The Long Gauntlet",
        "hint": "Everything from this chapter, back to back. Take it one piece at a time.",
        "start": (60, 560),
        "theme": ((45, 35, 55), (205, 190, 220)),
        "platforms": [(0, 610, 180, 50), (560, 610, 140, 50), (870, 610, 130, 50)],
        "invisible_platforms": [(320, 610, 140, 30)],
        "reverse_zone": (180, 480, 260, 180),
        "shuttle_platforms": [
            {"rect": (700, 610, 110, 30), "axis": "x", "range": 65, "speed": 85, "phase": 0.0},
        ],
        "saws": [{"center": (900, 586), "radius": 18}],
        "goal": (920, 530, 50, 80),
    },

    # ---- 40: the capstone -- the hardest level in the game, laid out
    # as one long multi-stage corridor (never two hazards sharing the
    # same footprint -- every stage is individually proven elsewhere in
    # this chapter or in chapters 1-2, just chained back to back one
    # more time, the same philosophy "Final Gauntlet"/"The Reckoning"
    # already used), finishing on the same fake-door twist that's
    # closed out this game's hardest levels from the start.
    #
    # Layout (x ranges): 0-150 start | 150-240 gap (90px) | 240-350
    # collapsing tile | 350-440 gap (90px) | 440-630 solid w/ decoy
    # spike right after the landing (20px clearance before it, 110px
    # after -- close enough to the gap that the SAME jump off the
    # collapsing tile clears gap+decoy together while still fully
    # grounded, not relying on a coyote-time edge trick) | 630-730
    # gap (100px) under combined reverse+wind | 730-800 solid landing
    # w/ a saw patrol and the decoy door | 800-900 gap bridged by a
    # shuttle platform | 900-1000 final platform, the real door.
    {
        "name": "The Last Door",
        "hint": "The whole game, once more, for real this time.",
        "start": (60, 560),
        "theme": ((18, 16, 22), (90, 80, 100)),
        "platforms": [
            (0, 610, 150, 50),
            (440, 610, 190, 50),
            (730, 610, 70, 50),
            (900, 610, 100, 50),
        ],
        "collapsing": [(240, 610, 110, 30)],
        "decoy_spikes": [(460, 584, 60, 26)],
        "reverse_zone": (630, 480, 100, 180),
        "wind_zones": [{"rect": (630, 0, 100, 700), "force": -60.0}],
        "saw_patrols": [
            {"center": (765, 586), "radius": 18, "axis": "x", "range": 20, "speed": 120},
        ],
        "shuttle_platforms": [
            {"rect": (860, 610, 100, 30), "axis": "x", "range": 55, "speed": 90, "phase": 0.0},
        ],
        "goal": (750, 530, 50, 80),
        "goal_alt": (925, 530, 50, 80),
        "goal_trigger_dist": 90,
    },
]
