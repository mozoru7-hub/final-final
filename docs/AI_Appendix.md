# AI Appendix

AI tools were used as a programming support tool for Adam's weight device production line project. The final project was still reviewed, tested, corrected, and adapted manually.

## Example Prompt
Create a Python production line simulation for a digital weight device with platform, load cell, amplifier, controller, display, and enclosure components. Include quality control, calibration, component buffers, assembly, final inspection, and a Tkinter HMI.

## How the Output Was Used
The AI suggested separating the backend production logic from the HMI. This helped create `backend/weight_device_line.py` for the simulation and `desktop_hmi/hmi.py` for the user interface.

## Manual Corrections
- Changed the product concept from an RC car to a digital weight device.
- Replaced the student name with Adam.
- Added calibration tolerance logic.
- Updated the HMI labels, component stations, website, Docker settings, and Grafana names.
- Ran pytest to confirm the backend behavior.

## Responsibility Statement
AI was used only as support. The final submitted project was checked, edited, and tested before submission.
