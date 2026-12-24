# TV design rules

*Written apart from the Kodi code, so any TV app can follow them. Sizes are for a 1920 x 1080 picture; a 4K TV doubles them. "In the app" means it is in the Kodi TV version and was seen on the desktop rig.*

## The remote

| Rule | In the app |
| --- | --- |
| Up, Down, Left, Right, OK and Back reach and do everything | Mostly; see the audit in [TV-ROADMAP.md](TV-ROADMAP.md) |
| Something is always selected, from the moment a page opens | Mostly |
| Back goes one step back. From the top level it leaves to the TV's own home | The first yes, the second not yet |
| Holding OK opens the menu for a title | From 1.1, not re-tested |
| No Back button on the screen | Yes |
| Words fit a remote: "Press OK", "Select". Never "tap", "click" or "your browser" | "Tap" is gone; "your browser" is still on the sign-in pages |

## What is selected

- A button or a row: a blue outline (`#0A84FF`), 6 wide, following its own shape.
- A poster or picture: a white outline, 8 wide, drawn inside its own size, so nothing moves and no title is covered.
- A slightly lighter grey is never enough by itself.
- The tab you are on is blue text on a grey pill. That is a different look from the outline, because "where I am" and "what I have selected" are two things.

## Space

- 72 free at the left and right of every row. Google asks for about 5 % (96); whether 72 is safe is a check for a real TV.
- A row shows whole posters only: 232 x 348 with 24 between them gives 7.
- A title gets two lines under its poster. No text is cut off and no two texts overlap.

## Long lists

- No "Next page". A row holds up to 40 titles. A full page loads 60 more when the selection is three rows from the end, and keeps its place.

## The menu at the left (DEC-TV-004)

- Closed: a strip of icons, the current page's icon in blue. Left at the start of a row opens it with names; Right, or OK on the current page, goes back.
- The page moves over and nothing is covered. Seven posters when closed, six whole ones when open.
- The selected item is a white plate with black text. A tab switched off in the settings is passed over.
- In the search box, Up also opens the menu, because Left first moves through the typed text.
