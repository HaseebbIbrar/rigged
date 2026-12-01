"""
game/levels.py
All 10 level definitions for Rigged, as plain data. Every level is a
single screen (0-1000 x 0-700) and leans on a small, reusable set of
"trick" primitives that game/play.py knows how to run:

  platforms          - solid, always-drawn floor/platform rects
  collapsing         - platforms that crumble a beat after being stood on
  spike_triggers     - invisible trigger zone -> a spike telegraphs a rise
                        over `delay` seconds, lethal only once mostly risen
  reverse_zone        - a single tinted rect that negates left/right input
  invisible_platforms - solid rects drawn with a very low-alpha hint only
  decoy_spikes        - spike *visuals* with no collision/death check at all
  ceiling_drop         - a trigger column that arms a descending block over
                          a corridor; lethal only once mostly dropped, then
                          it retracts and re-arms, so no level can soft-lock
  goal / goal_alt       - the real door, or a decoy door that is swapped for
                           the real one (goal_alt) once the player approaches

Geometry is kept deliberately conservative throughout (gaps well inside a
full jump's reach, every hazard telegraphed for well over its lethal
threshold) because there is no way to interactively playtest pygame in
the environment this was authored in -- fairness was designed in, not
tuned by feel.
"""

LEVELS = [
    {
        "name": "First Steps",
        "hint": "Arrow keys / A-D to move, Space or Up to jump. Reach the green door.",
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
        "hint": "The tinted zone reverses left and right. Think before you move.",
        "start": (60, 560),
        "platforms": [(0, 610, 260, 50), (380, 610, 120, 30), (620, 610, 380, 50)],
        "reverse_zone": (260, 480, 300, 180),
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
        "hint": "Not everything that looks dangerous is. Probably.",
        "start": (60, 560),
        "platforms": [(0, 610, 1000, 50)],
        "decoy_spikes": [(430, 610, 120, 26)],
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
        "decoy_spikes": [(420, 610, 100, 26)],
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
]
