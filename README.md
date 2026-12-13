# Smart Home 3D Dashboard

A touch-friendly 3D view of a real apartment inside Home Assistant: rooms light up when the lamps are on, and lights, blinds, awnings, sockets and kitchen appliances are controlled where they physically are.

Personal project, running on a single apartment. This repository is a **curated, anonymised excerpt** for portfolio purposes: the floor plan and device layout in it are fictitious.

![3D kitchen view](docs/images/03-kitchen-controls.jpg)

## The problem

Home Assistant usually presents a home as long lists of switches and cards. On a wall tablet that is slow to read: which lamp is "switch 4"? Which blind is open? The goal was an interface anyone at home can understand at a glance.

## What the dashboard does

- Rotatable, zoomable 3D model with room selection and a day / evening appearance
- Rooms are lit according to the real state of the lamps (pre-baked light maps)
- Controls placed on the objects: lights, sockets, blinds, awnings, appliances
- Grouped kitchen appliances: one button per cabinet column, then a detail popup
- A per-room panel with covers, thermostats and sensor readings
- A lightweight image-based variant for less capable screens
- Deliberately careful controls: sockets always ask for confirmation, garage items twice more

| Day | Evening |
|---|---|
| ![Day render](docs/images/01-day-render.jpg) | ![Night render](docs/images/02-night-render.jpg) |

## Two views of the same home

A lightweight image-based view for the wall tablet, with pre-rendered layers and buttons projected from the same camera:

![Image-based view](docs/images/06-image-based-view.jpg)

The real-time 3D card, seen as a whole:

![3D overview](docs/images/04-overview-evening.jpg)

https://github.com/user-attachments/assets/a20a853f-dea2-400d-8894-2f438027bae6


## Floor plan editor

Devices are placed by hand on a plan, and every generator reads that one file (sample apartment shown):

![Floor plan editor](docs/images/05-floorplan-editor-sample.png)

## How it works

```
floor plan editor (HTML/JS)
        │  layout.json
        ▼
Blender (Python, Cycles) ── light maps ──► web card (three.js) ──► Home Assistant
        │
        └── Python generators ──► Lovelace dashboards and popups
```

| Layer | Tools |
|---|---|
| Platform | Home Assistant, Lovelace, REST and WebSocket APIs |
| 3D | Blender 4.5, Cycles light baking, KTX2 textures |
| Front end | JavaScript, three.js, esbuild |
| Tooling | Python, a standalone HTML floor plan editor, Playwright for visual checks |
| Devices | Zigbee2MQTT, Shelly, Sonoff, motorised covers, smart thermostats and appliances |

## My role

I defined the requirements and safety rules, supplied the plans, photos and measurements, placed furniture and devices with the editor, installed and replaced hardware, and tested the result on the real dashboard, reporting what was wrong.

The code was **developed with an AI assistant (Claude)** working under my direction. The 3D card and baking pipeline build on an open-source kit, see [NOTICE.md](NOTICE.md).

## The devices behind the graphics

Behind every button there is a physical device. Part of the Zigbee network, as seen in Zigbee2MQTT, with signal quality and power source (device names are the household's own, in French and Italian):

![Zigbee devices](docs/images/07-zigbee-devices.jpg)

The mesh network itself: the coordinator (yellow dot), the devices and the radio links between them, as drawn by Zigbee2MQTT.

![Zigbee network map](docs/images/08-zigbee-map.png)

## Safety alerts

Home automations send phone notifications for the events that cannot wait:

```mermaid
flowchart LR
    S[Smoke detector] --> HA[Home Assistant]
    W[Water leak sensor] --> HA
    L[Failed login or banned IP] --> HA
    HA -->|critical sound, smoke only| P[Phones]
    HA -->|standard notification| P
```

## Problems solved along the way

- A balcony lamp button appeared in the kitchen: two lamps with similar names were merged when their bounding boxes were computed.
- An L-shaped LED strip placed its button in the middle of the floor: the button now sits on the longest segment.
- Replacing a faulty relay changed entity IDs: every dashboard and generator had to be updated and re-checked.
- Too many icons in the kitchen: appliances are grouped and hidden when viewed from other rooms.

## What is in this repository

| Folder | Content |
|---|---|
| `editor/` | Floor plan editor with a fictitious sample apartment. Open `floorplan-editor.html` in a browser |
| `dashboard/` | Generators for the 3D card configuration and the Home Assistant dashboards |
| `blender/` | Device catalogue, camera framing and post-processing helpers |

Code, comments, editor and labels are in English. The only Italian left is in the configuration keys required by the third-party 3D card. Screenshots and the video come from the live system, so their interface is in French.

## Limitations

- This is an excerpt: the apartment model, the third-party kit and the baked assets are not included, so it does not run end to end.
- One home only. It is not a multi-property management system.
- Appliance popups and confirmations depend on specific integrations and on the `browser_mod` add-on.
- No energy-saving figures were measured.
