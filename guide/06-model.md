# 6. Build the model

In: `reading.md` and the registered sheets from [step 5](05-drawings.md). Out: `build/model.blend`, made only by the house's `build.py` and `tools/model/save.py`.

```
blender -b --factory-startup --python-exit-code 1 -P tools/model/save.py -- HOME.toml
```

It ends with `SAVED` and the number of objects.

## The build script

`build.py` has one function, `build()`, that makes the whole house in an empty file. It writes positions in the sheet's own millimetres through `parts.Plan`, counted from the point the drawing's dimension chains start at, so each number can be found in `reading.md` and on the sheet:

```python
import parts

p = parts.Plan(origin=(0.0, 7.2))     # the model's x and y of the sheet point the millimetres count from: here the house's top left corner


def build():
    parts.fresh("House")
    p.wall("Wall_Street", (0, 0, 10800, 250), z0=-.3, z1=2.75, holes=[(1200, 2700, 1.2, 2.4)])     # a hole: from, to along the wall in mm; sill, head in m above z0
    p.window("Window_Front_Room", (1200, 60, 2700, 190), z=0, sill=.9, head=2.1, panes=3)
    p.door("Front_Door", (4600, 0, 5600, 250), z=0, hinge="left", swing=-85)
```

`example/build.py` is a whole house written so. `tools/model/parts.py` has walls with holes, floors, gables, roofs, windows, doors that open, stairs, furniture made of blocks, lamps, lawns, beds, bushes and trees, and materials by plain name. A house that needs more adds it to `parts.py`, so the next house has it too.

Build in this order, saving and looking after each: the outside walls and floors, the inner walls, the openings, the roofs, the stairs and levels, the rooms' fittings and furniture, the lamps, then the garden. Run the plan check of [step 7](07-check.md) as soon as the walls stand.

## What the tools depend on

- One object per thing, named for what it is (`Wall_Street`, `Kitchen_Table`), in the collection that says what kind it is: Walls, Floors, Roofs, Openings, Fittings, Furniture, Lamps, Garden, Ground. The pictures decide what to cut by collection, and the dashboard finds things by name.
- Anything that can be picked up has `loose` set and stands on its own foot, so the owner can move it.
- A thing that opens has its origin on its hinge and an `open` figure from 0 (shut) to 1 that turns it.
- Each lamp has its own glowing material and a light inside it, named after it (`Lamp_Kitchen_1`, `Lamp_Kitchen_1_Light`), so each zone can be lit alone.
- The ground is a slab with sides, not a sheet, so the plot stands like a model on a table.

## Keeping the owner's edits

`save.py` reads the file it saved before and carries into the new build every loose thing that was moved or turned and every object that was added by hand, and leaves out every loose thing that was deleted. A dated copy of the old file goes to `build/before/`. So the script stays the only source of the house, and the owner can still rearrange the furniture in Blender.

Never write over the house's file any other way, and look for an open Blender window with unsaved changes before saving. A test Blender gets its own `BLENDER_USER_CONFIG` folder, so its file never lands in the owner's list of recent files.

## Working in the owner's Blender

Change the model by editing `build.py` and running `save.py` headless. With the Blender MCP server ([step 1](01-set-up.md#the-blender-mcp-server)) an agent can also look at the Blender the owner has open and try a change there in small blocks of code, checked with a screenshot. Each call runs in a fresh namespace, so call a function directly rather than relying on `if __name__ == "__main__"`. Everything done live is also written into `build.py` the same day, or the next rebuild loses it. Only one agent changes the owner's Blender at a time. Never save the owner's file unasked: a window the owner closed without saving stays unsaved.

`parts.py` refuses a wall, floor, roof, door or box given the wrong way round or with no size, naming the object: on the first house such a wall silently became a small box and hid a 4.1 m drop in the ground.

Right when: `save.py` ends with `SAVED`, the checks of step 7 are clean, and furniture the owner moved by hand is where the owner left it after a rebuild.

## On the first house

The build script grew to about 9,000 lines in 17 files: one for each wing, one for the garden read from the garden plan, and one each for doors and windows, furniture, the rooms' fittings, the lamps and switches (in the electrical sheets' own millimetres), the plumbing, and the twelve sprinkler stations. Each part keeps the millimetres of the sheet it was read from, so any number can be checked against its sheet.
