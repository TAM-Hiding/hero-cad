# Adaptive viewport presentation

Presentation settings are global application preferences. They do not enter
`.hcad` parameters, feature history, Undo/Redo or manufacturing exports.

## Appearance and emphasis

Settings → Preferences → Appearance exposes the existing palette RGB roles for
body targets, face/edge selections, active sketch geometry/plane, operation
previews and both Orange/Celadon X-Ray presets. RGB edits activate the shared
Custom palette; Inherit removes that role's override. The experimental palette
editor remains another view of the same settings.
Body target color inherits the original selected-face color until explicitly
overridden, retaining the intent of existing user palettes.

Additional controls adjust highlight intensity, support-plane opacity, active and
inactive brightness, operation preview opacity and isolation emphasis. Highlight
intensity starts at 120%. Body overlays use increased opacity (0.32→0.384) and
line weight (2→2.4 px), so emphasis still changes for white/already bright colors.
Selected planar/trimmed faces gain a cached display-boundary outline above 100%;
it excludes tessellation diagonals and does not become selectable geometry.
Closed faces without display boundaries still use their existing fill highlight.

## Context X-Ray

Preferences → Context X-Ray independently configures ordinary modeling, creating
a sketch, editing a sketch, the overlapping-face candidate chooser, operation
preview and body isolation. Each accepts Inherit, Off, Celadon or Orange. The
face-selection setting deliberately scopes the stable candidate chooser, rather
than flashing X-Ray on every ordinary face click.

Defaults are Inherit, retaining existing viewport and legacy sketch-opacity
behavior. Explicit Off makes the context opaque. An explicit Orange/Celadon
policy enables its X-Ray using sketch opacity while editing and general opacity
otherwise. Changing a context setting while it is active reapplies its policy.

Manual X-Ray choices remain available. Within a context they temporarily override
its policy and restore the outer context on exit; only ordinary-model manual
choices update the remembered normal X-Ray mode. The Viewport preference's mode
control represents that normal state, rather than following temporary contexts.
Manual Off overrides inherited sketch X-Ray; selecting a preset again resumes
inherited sketch transparency. When an inherited sketch has no explicit context
policy, the existing Enable Sketch X-Ray checkbox still controls transparency.

Nested contexts restore deterministically even if an outer dialog closes before
an inner one. Document replacement clears temporary contexts. No automatic state
is written to the normal-mode preference. Orange and Celadon colors are separately
customizable, as are their selection colors; arbitrary additional named presets
are deferred to avoid a second preset-management system.

## High Visibility

View → High Vis is a temporary toggle; the default shortcut is Ctrl+Shift+H.
Preferences → High Visibility customizes its profile and shortcut. Bare sketch
keys and common file/edit/window shortcuts are rejected. An empty shortcut
removes the binding while leaving the menu action accessible.

Defaults emphasize active geometry in bright green, its support plane in green,
selected references in yellow, previews in cyan and snap indicators in yellow.
Line weight, plane opacity, snap size/stroke, preview opacity and unrelated
geometry brightness are independently adjustable. High Vis never reveals hidden
bodies, changes sketch visibility, changes the active plane or edits geometry.
Turning it off restores the latest underlying preferences, including ordinary
settings edited while High Vis was active. The enabled flag is session-only; its
appearance profile persists normally.

## Persistence and reset

Existing QSettings keys remain in use. Palette version 1 accepts an optional
validated `presentation` object, alongside optional new RGB roles. Exports include
emphasis/context/High Vis settings and aliases of existing general/sketch X-Ray
opacity/enable settings; imports validate the entire snapshot before publishing.
Old palettes without that object retain current presentation preferences. Native
model schemas are unchanged by this viewport work.

Restore Category Defaults resets the chosen Preferences category. Reset entire
palette clears RGB overrides and restores the new presentation profile defaults;
existing Viewport opacity controls retain their own category reset. Temporary
High Vis/context state is never serialized in a palette or native document.

Appearance updates use existing actors and cached display geometry, coalescing
preference-triggered refreshes. No continuous repaint timer, Boolean evaluation
or native geometry mutation is introduced. Selected-face boundary extraction is
cached by its selected display input and rebuilt only when that input changes.

## Automated verification and workstation checks

Focused xcb/Xvfb tests cover real preference controls, body opacity at white,
context/manual restoration and out-of-order close, opaque sketch contexts,
High Vis restoration/hidden-body safety, rendered green sketch pixels, cached
face outlines, palette roundtrip/strict failure isolation, legacy palettes and
shortcut validation. The combined new/existing appearance/preferences/opacity
run passed 67 cases before adding one reserved-shortcut case; the targeted final
shortcut/palette follow-up passed all eight cases. These groups overlap. The
consolidated sprint suite provides the final unique count.

Physical workstation verification remains distinct. Check nested sketch/preview/
isolation/candidate transitions; compare white/high-saturation body highlights;
customize Orange/Celadon; toggle High Vis on a buried sketch and return; change
ordinary colors while High Vis is active; import/export a palette; verify hidden
bodies stay hidden and saved/exported geometry remains unchanged.
