# Voluma Scan to IFC report

Turns a [Voluma](https://voluma.ai) scene with an LCC2 scan into:

- **An IFC model** (IFC4) with storeys, rooms and their areas, walls, roof, doors and windows.
- **A presentation in your scene**: a first-person walk, a 3D floorplan with the IFC model, one cutaway view per storey with room measurements, and thumbnails. It arrives as unsaved changes for you to review.
- **A report** (A4 PDF) with plans, dollhouse cutaways, room areas, floor finishes and a checklist for a site visit.

Ask for it in your own words, for example: *"Turn my scene Garden house into an IFC model and a report."*

It needs the **voluma** plugin from the same marketplace for the connection to Voluma, the scene open in Voluma Studio, and Python 3. The assistant runs Python scripts on your computer and installs the packages they need into a separate environment in its working folder.

The assistant measures from the scan, so check the result: it tells you how confident it is about each room, which floor finishes it could not see, and what to check on site.
