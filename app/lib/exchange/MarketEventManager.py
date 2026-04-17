import os
import random
from dataclasses import dataclass


def _read_bool(env_value, default=True):
    if env_value is None:
        return default
    return str(env_value).strip().lower() in {"1", "true", "yes", "on"}


def _clamp(value, min_value, max_value):
    return max(min_value, min(max_value, value))


@dataclass(frozen=True)
class MarketEventDefinition:
    code: str
    name: str
    description: str
    weight: float
    min_duration: int
    max_duration: int
    profile: dict


class MarketEventManager:
    def __init__(self, symbol: str):
        self.symbol = symbol
        self.enabled = _read_bool(os.getenv("MARKET_EVENTS_ENABLED"), default=True)
        self.event_probability = _clamp(float(os.getenv("MARKET_EVENTS_PROBABILITY", "0.12")), 0.0, 1.0)
        self.default_min_duration = max(1, int(os.getenv("MARKET_EVENTS_MIN_DURATION", "8")))
        self.default_max_duration = max(self.default_min_duration, int(os.getenv("MARKET_EVENTS_MAX_DURATION", "18")))

        seed = os.getenv("MARKET_EVENTS_SEED")
        self._rng = random.Random()
        if seed is not None and seed != "":
            self._rng.seed(f"{seed}:{symbol}")

        self._catalog = self._build_catalog()
        self._active_event = None
        self._active_start = None
        self._active_end = None
        self._last_tick_seen = None
        self.control_mode = "random"  # or "manual"
        self.manual_default_duration = 10
        self.pending_manual_trigger = None
        self.mode_locked = False

    def _build_catalog(self):
        min_d = self.default_min_duration
        max_d = self.default_max_duration
        return [
            MarketEventDefinition(
                code="LIQUIDITY_CRUNCH",
                name="Liquidity Crunch",
                description="Less depth and wider spreads.",
                weight=1.0,
                min_duration=min_d,
                max_duration=max_d,
                profile={
                    "total_liquidity_multiplier": 0.45,
                    "num_levels_multiplier": 0.70,
                    "pct_bounds_multiplier": 1.45,
                    "stddevperc_multiplier": 1.20,
                    "noise_level_multiplier": 1.60,
                },
            ),
            MarketEventDefinition(
                code="LIQUIDITY_SURGE",
                name="Liquidity Surge",
                description="More depth and tighter spreads.",
                weight=1.0,
                min_duration=min_d,
                max_duration=max_d,
                profile={
                    "total_liquidity_multiplier": 1.60,
                    "num_levels_multiplier": 1.20,
                    "pct_bounds_multiplier": 0.75,
                    "stddevperc_multiplier": 0.85,
                    "noise_level_multiplier": 0.70,
                },
            ),
            MarketEventDefinition(
                code="BUY_PRESSURE",
                name="Buy Pressure",
                description="More bid-side liquidity than ask-side.",
                weight=0.8,
                min_duration=min_d,
                max_duration=max_d,
                profile={
                    "liquidity_skew_shift": 0.30,
                    "noise_level_multiplier": 1.15,
                },
            ),
            MarketEventDefinition(
                code="SELL_PRESSURE",
                name="Sell Pressure",
                description="More ask-side liquidity than bid-side.",
                weight=0.8,
                min_duration=min_d,
                max_duration=max_d,
                profile={
                    "liquidity_skew_shift": -0.30,
                    "noise_level_multiplier": 1.15,
                },
            ),
            MarketEventDefinition(
                code="VOLATILITY_SPIKE",
                name="Volatility Spike",
                description="Noisy liquidity with wider distribution.",
                weight=0.9,
                min_duration=min_d,
                max_duration=max_d,
                profile={
                    "pct_bounds_multiplier": 1.60,
                    "stddevperc_multiplier": 1.40,
                    "noise_level_multiplier": 2.00,
                    "total_liquidity_multiplier": 0.75,
                },
            ),
        ]

    def _pick_event(self):
        weights = [event.weight for event in self._catalog]
        return self._rng.choices(self._catalog, weights=weights, k=1)[0]

    def _clear_event(self):
        self._active_event = None
        self._active_start = None
        self._active_end = None

    def update(self, tick_time: int):
        # Prevent multiple random draws for the same market tick.
        if self._last_tick_seen == tick_time:
            return
        self._last_tick_seen = tick_time

        # Expire active event if time has passed
        if self._active_event is not None and tick_time > self._active_end:
            self._clear_event()

        if not self.enabled:
            return

        # If an event is already active, do nothing
        if self._active_event is not None:
            return

        # Manual mode: only apply pending triggers
        if self.control_mode == "manual":
            if self.pending_manual_trigger is not None:
                event, duration = self.pending_manual_trigger
                self._active_event = event
                self._active_start = tick_time
                self._active_end = tick_time + duration - 1
                self.pending_manual_trigger = None
            return

        # Random mode: use probability to trigger
        if self.control_mode == "random":
            if self._rng.random() > self.event_probability:
                return
            event = self._pick_event()
            duration = self._rng.randint(event.min_duration, event.max_duration)
            self._active_event = event
            self._active_start = tick_time
            self._active_end = tick_time + duration - 1

    def get_liquidity_profile(self):
        if self._active_event is None:
            return {}
        return dict(self._active_event.profile)

    def get_public_state(self, tick_time: int):
        if self._active_event is None:
            return {
                "active": False,
                "code": "NORMAL",
                "name": "Normal",
                "description": "Normal liquidity conditions.",
                "remaining_seconds": 0,
            }

        return {
            "active": True,
            "code": self._active_event.code,
            "name": self._active_event.name,
            "description": self._active_event.description,
            "remaining_seconds": max(0, self._active_end - tick_time + 1),
        }
 
    def initialize_control_mode(self, mode: str):
        if self.mode_locked == True:
            raise RuntimeError("Control mode is locked and cannot be changed.")
        else :
            if mode not in {"random", "manual"}:
                raise ValueError("Invalid control mode. Must be 'random' or 'manual'.")
            self.control_mode = mode
            self._clear_event()
            self.pending_manual_trigger = None

    def request_manual_event(self, event_code: str, duration: int = None):
        if self.control_mode != "manual":
            raise RuntimeError("Cannot request manual event when control mode is not 'manual'.")
        event = next((e for e in self._catalog if e.code == event_code), None)
        if event is None:
            raise ValueError(f"Invalid event code: {event_code}")
        if duration is None:
            duration = self.manual_default_duration
        else:
            duration = max(2, int(duration))
        self.pending_manual_trigger = (event, duration)
    
    def get_control_state(self):
        return {
            "control_mode": self.control_mode,
            "pending_manual_trigger": {
                "event_code": self.pending_manual_trigger[0].code,
                "duration": self.pending_manual_trigger[1],
            } if self.pending_manual_trigger else None
        }
