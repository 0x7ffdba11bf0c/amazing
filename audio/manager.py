"""Optional background music and sound effects powered by Pygame mixer."""

import importlib
import math
import sys
from array import array
from pathlib import Path
from typing import Any

from audio.settings import normalize_audio_settings


try:
    pygame: Any = importlib.import_module("pygame")
except ImportError:
    pygame = None


class AudioManager:
    """Manage selectable MP3 music, procedural fallback, and sound effects."""

    _EFFECTS = {
        "combat": ((220.0, 0.8), (165.0, 0.5)),
        "battle_hit": ((165.0, 0.65), (110.0, 0.35)),
        "critical_hit": ((330.0, 0.7), (440.0, 0.65), (660.0, 0.4)),
        "heal": ((523.25, 0.55), (659.25, 0.45)),
        "guard": ((110.0, 0.75), (146.83, 0.45)),
        "status": ((293.66, 0.55), (220.0, 0.4)),
        "chest_open": ((523.25, 0.7), (783.99, 0.5)),
        "victory": ((392.0, 0.7), (523.25, 0.5)),
        "boss_victory": ((392.0, 0.7), (523.25, 0.7), (659.25, 0.7)),
    }

    def __init__(self, backend: Any = None,
                 audio_directory: Path | None = None) -> None:
        self._pygame = pygame if backend is None else backend
        self._audio_directory = (
            Path(__file__).resolve().parent
            if audio_directory is None else audio_directory
        )
        self._settings = normalize_audio_settings({})
        self._available = False
        self._music_channel: Any = None
        self._effects_channel: Any = None
        self._music_sound: Any = None
        self._effects: dict[str, Any] = {}
        self._active_music_track = ""

    def music_tracks(self) -> list[str]:
        """List selectable MP3 files placed directly in the audio folder."""
        if not self._audio_directory.is_dir():
            return []
        return sorted(
            path.name for path in self._audio_directory.iterdir()
            if path.is_file() and path.suffix.lower() == ".mp3"
        )

    def initialize(self, settings: dict[str, Any]) -> bool:
        """Initialize mixer and start audio, or report unavailable playback."""
        self.configure(settings)
        if self._pygame is None or not hasattr(self._pygame, "mixer"):
            if not self._settings["audio_enabled"]:
                return False
            print("Audio unavailable: Pygame mixer is not installed.",
                  file=sys.stderr)
            return False

        mixer = self._pygame.mixer
        if not self._settings["audio_enabled"]:
            mixer.quit()
            return False
        try:
            mixer.quit()
            mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            mixer.set_num_channels(2)
            self._music_channel = mixer.Channel(0)
            self._effects_channel = mixer.Channel(1)
            self._music_sound = self._make_sound(
                ((55.0, 0.6), (82.5, 0.35), (110.0, 0.2)),
                4.0, 0.2, False
            )
            self._effects = {
                name: self._make_sound(notes, 0.22, 0.32, True)
                for name, notes in self._EFFECTS.items()
            }
        except (self._pygame.error, OSError) as error:
            print(f"Audio unavailable: {error}", file=sys.stderr)
            self._available = False
            return False

        self._available = True
        self.configure(settings)
        return True

    def configure(self, settings: dict[str, Any]) -> None:
        """Apply validated settings and start/stop music as requested."""
        self._settings = normalize_audio_settings(settings)
        if not self._available:
            return
        if not self._settings["audio_enabled"]:
            self._music_channel.stop()
            self._effects_channel.stop()
            self._pygame.mixer.music.stop()
            return
        self._music_channel.set_volume(self._settings["music_volume"])
        self._effects_channel.set_volume(self._settings["effects_volume"])
        music_track = self._settings["music_track"]
        if music_track:
            track_path = self._audio_directory / music_track
            if not track_path.is_file():
                print(
                    f"Selected background music was not found: {track_path}",
                    file=sys.stderr
                )
                music_track = ""
            elif self._active_music_track != music_track:
                try:
                    self._music_channel.stop()
                    self._pygame.mixer.music.stop()
                    self._pygame.mixer.music.load(str(track_path))
                    self._pygame.mixer.music.set_volume(
                        self._settings["music_volume"]
                    )
                    self._pygame.mixer.music.play(-1, fade_ms=800)
                except (self._pygame.error, OSError) as error:
                    print(
                        f"Could not play background music {track_path}: "
                        f"{error}",
                        file=sys.stderr
                    )
                    music_track = ""
                else:
                    self._active_music_track = music_track
            else:
                self._pygame.mixer.music.set_volume(
                    self._settings["music_volume"]
                )
                if not self._pygame.mixer.music.get_busy():
                    self._pygame.mixer.music.play(-1, fade_ms=800)

        if not music_track:
            if self._active_music_track:
                self._pygame.mixer.music.stop()
                self._active_music_track = ""
            if not self._music_channel.get_busy():
                self._music_channel.play(
                    self._music_sound, loops=-1, fade_ms=800
                )

    def play_event(self, event: str) -> bool:
        """Play a known effect; return False when optional audio is absent."""
        if event not in self._EFFECTS:
            raise ValueError(f"unknown audio event: {event}")
        if not self._available or not self._settings["audio_enabled"]:
            return False
        self._effects_channel.play(self._effects[event])
        return True

    def _make_sound(
            self, notes: tuple[tuple[float, float], ...],
            duration: float, amplitude: float,
            fade_out: bool) -> Any:
        sample_rate = 22050
        sample_count = int(sample_rate * duration)
        samples = array("h")
        for index in range(sample_count):
            time = index / sample_rate
            wave = sum(
                math.sin(2 * math.pi * frequency * time) * weight
                for frequency, weight in notes
            )
            envelope = 1.0
            if fade_out:
                fade_in = min(1.0, index / (sample_rate * 0.015))
                fade = min(1.0, (sample_count - index)
                           / (sample_rate * 0.12))
                envelope = min(fade_in, fade)
            sample = int(max(-1.0, min(1.0, wave))
                         * amplitude * envelope * 32767)
            samples.append(sample)
        if sys.byteorder == "big":
            samples.byteswap()
        return self._pygame.mixer.Sound(buffer=samples.tobytes())
