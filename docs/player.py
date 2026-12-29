"""Plays the MML that arrives, with plain Pyxel. Runs in player.html.

SPDX-License-Identifier: MIT
"""

import pyxel
from js import window

CHANNELS = 4
WIDTH, HEIGHT = 128, 64


class Player:
    def __init__(self):
        pyxel.init(WIDTH, HEIGHT, title="Pyxel Zundamon", fps=30)
        self.mouth = 0
        window.voiceState = "ready"
        pyxel.run(self.update, self.draw)

    def playing(self):
        return any(pyxel.play_pos(channel) is not None for channel in range(CHANNELS))

    def update(self):
        if window.voiceStop:
            window.voiceStop = False
            pyxel.stop()
        elif not self.playing() and window.voiceQueue.length:
            sounds = []
            for code in window.voiceQueue.shift():
                sound = pyxel.Sound()
                sound.mml(code)
                sounds.append(sound)
            # Everything is made first, so that the four channels start together
            for channel, sound in enumerate(sounds):
                pyxel.play(channel, sound)
        state = "playing" if self.playing() else "ready"
        if window.voiceState != state:
            window.voiceState = state
        if state == "ready":
            self.mouth = 0
        elif pyxel.frame_count % 3 == 0:
            self.mouth = pyxel.rndi(1, 8)

    def draw(self):
        pyxel.cls(1)
        x, y = WIDTH // 2, HEIGHT // 2
        pyxel.rect(x - 24, y - 22, 48, 44, 11)
        pyxel.rectb(x - 24, y - 22, 48, 44, 7)
        pyxel.line(x, y - 28, x, y - 23, 7)
        pyxel.circ(x, y - 29, 2, 8 if self.mouth else 13)
        blink = pyxel.frame_count % 120 < 4
        for side in (-10, 10):
            if blink:
                pyxel.line(x + side - 3, y - 8, x + side + 3, y - 8, 1)
            else:
                pyxel.rect(x + side - 3, y - 12, 7, 9, 1)
                pyxel.pset(x + side + 1, y - 10, 7)
        pyxel.rect(x - 9, y + 8 - self.mouth // 2, 19, self.mouth + 1, 2)


Player()
