# Initial Prompt
I am going to move this to the prototype stage! This next step I want to move this onto hardware. Part of the design goal is to be able to never look at a screen with the process of getting the scroll. An ideal hardware setup in this moment would:

- Automatically turn on and off
    - Automatically turns on in the mornings ~06:00 and runs the script
    - Turns itself off ~09:30 to conserve electricity
- USB Connection Detection
    - Detect when the kindle is plugged in and trigger the scroll creation and population onto the device
- Automatically pull any new changes on startup
    - Need the newest version of script creations
- Non-screen way of showing status
    - Audio tone for now, later an arduino setup with LED's?
- Can be connected to via ssh for setup and any needed maitenance
- Will have to be made on an RPI 3B+
    - (only one I have)

What are the feasibilities of all these points? Let's focus on getting the usb connection detection with the kindle first as that removes the need for a screen which is what is wanted.
