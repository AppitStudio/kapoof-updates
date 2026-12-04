VERSION: 0.1.1
DETAILS:
new: Reproduce the issue, then choose Settings › About › Export Diagnostics… and save the text file. It contains Kapoof’s settings and recent effect events. You choose whether to share it with support@appitstudio.com.
improved: You may see a macOS message saying Kapoof wants to bypass the system’s private window picker and directly access your screen and audio. Kapoof needs a still image of an individual window to animate it without opening a picker each time you close or minimize a window. macOS groups this permission under Screen & System Audio Recording and may ask you again after setup. Kapoof uses this access only for still window images. The images stay in memory on your Mac and are discarded after use. Window images and system audio are never sent to Appit Studio. If you want to use desktop window effects, choose Allow when the message names Kapoof. You can review or change access in System Settings › Privacy & Security › Screen & System Audio Recording.
bug fix: Close and minimize effects can play when macOS misses the usual window notification. Fast Command-W can use a window image that is still being prepared, and canceled captures are skipped.
bug fix: If Kapoof gets stuck taking over a window effect, it now offers Retry after a short wait.
bug fix: Menu Bar Only removes the Dock icon immediately.
bug fix: On macOS 27.3, setup explains where to grant window-detection access under System & App Protection Override. If macOS offers a per-app choice, select the apps you want Kapoof to animate.
bug fix: Kapoof skips Banktivity windows while we investigate reported cursor interference.
note: Effects apply to individual window closes and minimizes. App Hide and Quit keep their system behavior. Some native macOS tab closes may still play a window effect.
