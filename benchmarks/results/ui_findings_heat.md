Found while running the heat conduction benchmarks through the window (what a user would meet), and what was done:

1. **A condition added after "Done picking" took the faces of the one before (fixed, with a test).** Add "Fixed temperature", click its face, press "Done picking", add a second condition:
   the second one took the old selection and the first lost its face (the panel kept the last selection of the 3D view after picking ended). `SetupPanel.pick_faces(None)` now
   forgets it; `tests/test_qt_setup.py::test_a_condition_added_after_done_picking_does_not_take_the_faces_of_the_last_one`. The runs use the other order that the panel recommends (click the faces first, then
   choose the type), which is not affected.
2. **The Results summary shows "Heat in 0 W / Heat out 0 W" for a study with fixed temperatures only.** The heat that flows through the fixed faces is in the lines below ("Fixed temperature: -53.44 W
   out", "Fixed temperature 2: 53.44 W out"), but the two big tiles suggest there is no heat flow. Not changed (a wording question); noted for the owner.
3. **The probes are cleared when the time slider moves** (and when the field changes). By design ("the labels stay until the field changes"), but for a transient result a person has to place the
   probes again for every time. A way to keep the probe positions and have the values follow the slider would save most of the work of reading a time history; a history chart of a
   point would do the same. Not changed.
4. **The "Max" and "Min" labels lie over the model and take the click meant for a probe** when the point sits under a label (a fin seen end-on: its middle is under "Max 100 C"). The click then
   does nothing and no probe is made. The runs click next to the label and type the exact position. Not changed; worth an issue (labels should not take clicks in probe mode, or the probe should
   be placed under them).
5. **Heat flows are printed with 3 to 4 significant digits** (5.55 W for 5.5514 W), so differences under about 0.01 % cannot be read from the window.
6. **The 3D view of a 5 mm fin in a 1500 px window is small** (the fin seen end-on is 40 px): picking its faces and probing it works, but needs an offset click; a "Zoom to this part" action would help.
7. **The panel rebuilds after every edit, and a control that was found a moment before can be gone** (the drop-down list of a combo box was deleted under the pointer after the choice,
   and a field was briefly missing after a condition was added). A person does not notice; the UI driver waits and tries again (`benchmarks/ui/helpers.py`). The driver's `choose()` raised
   "already deleted" after a correct choice until this was handled.
