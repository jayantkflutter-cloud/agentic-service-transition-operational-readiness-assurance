# Runbook: Pinewood Reception Screen (SVC-007)

Version 1.1, issued on 2027-07-13. Version 1.0 (dated 2027-02-02) was withdrawn when this version was published. Author: Rhea Kapoor.

## Service overview

The Pinewood Reception Screen shows room availability and visitor counts on the reception displays. Components: PRS-DISPLAY (the display software on each reception screen) and PRS-FEED (the feed that supplies room and visitor data).

## Routine operations

- Each Monday, check that every reception display shows today's date and the current room list.

## Common procedures

### Restart a display (PRS-DISPLAY)
1. On the reception PC, restart the `prs-display` service.
2. Confirm the screen shows today's date.

### Restart the feed (PRS-FEED)
1. Restart the `prs-feed` service.
2. Confirm the screen refreshes within 2 minutes.

## Handover note template

When the display engineer hands the screen to reception, fill in this note:

```
Screen location: <insert location>
Handed to: <insert name>
Date: <insert date>
```
