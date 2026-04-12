from lib.exchange.LiquidityCurve import generate_bimodal_liquidity_curve
from lib.models.exchange.Side import Side


class NPCManager:
    def __init__(self, order_book):
        self.order_book = order_book

    def _build_curve(self, mid_price, liquidity_profile=None):
        settings = {
            "pct_bounds": 0.1,
            "num_levels": 40,
            "total_liquidity": 600_000,
            "stddevperc": 0.02 / max(mid_price, 0.00001),
            "trough_depth": 0.45,
            "liquidity_skew": 0.0,
            "density_shape": 0.0,
            "noise_level": 0.02,
            "min_pdf": 0.0002,
            "decimal_places": 5,
        }
        profile = liquidity_profile or {}

        settings["pct_bounds"] *= float(profile.get("pct_bounds_multiplier", 1.0))
        settings["num_levels"] = max(8, int(round(settings["num_levels"] * float(profile.get("num_levels_multiplier", 1.0)))))
        settings["total_liquidity"] = max(
            50_000,
            int(round(settings["total_liquidity"] * float(profile.get("total_liquidity_multiplier", 1.0)))),
        )
        settings["stddevperc"] *= float(profile.get("stddevperc_multiplier", 1.0))
        settings["noise_level"] *= float(profile.get("noise_level_multiplier", 1.0))
        settings["liquidity_skew"] += float(profile.get("liquidity_skew_shift", 0.0))
        settings["trough_depth"] += float(profile.get("trough_depth_shift", 0.0))

        # Allow explicit overrides when needed.
        for key in (
            "pct_bounds",
            "num_levels",
            "total_liquidity",
            "stddevperc",
            "trough_depth",
            "liquidity_skew",
            "density_shape",
            "noise_level",
            "min_pdf",
            "decimal_places",
        ):
            if key in profile:
                settings[key] = profile[key]

        settings["pct_bounds"] = max(0.005, float(settings["pct_bounds"]))
        settings["num_levels"] = max(8, int(settings["num_levels"]))
        settings["total_liquidity"] = max(50_000, int(settings["total_liquidity"]))
        settings["stddevperc"] = max(0.00001, float(settings["stddevperc"]))
        settings["trough_depth"] = min(1.0, max(0.0, float(settings["trough_depth"])))
        settings["liquidity_skew"] = min(0.95, max(-0.95, float(settings["liquidity_skew"])))
        settings["density_shape"] = min(1.0, max(-1.0, float(settings["density_shape"])))
        settings["noise_level"] = max(0.0, float(settings["noise_level"]))
        settings["min_pdf"] = max(0.0, float(settings["min_pdf"]))
        settings["decimal_places"] = max(2, int(settings["decimal_places"]))

        min_price = mid_price * (1 - settings["pct_bounds"])
        max_price = mid_price * (1 + settings["pct_bounds"])
        return generate_bimodal_liquidity_curve(
            mid=mid_price,
            min_price=min_price,
            max_price=max_price,
            num_levels=settings["num_levels"],
            total_liquidity=settings["total_liquidity"],
            stddevperc=settings["stddevperc"],
            trough_depth=settings["trough_depth"],
            liquidity_skew=settings["liquidity_skew"],
            density_shape=settings["density_shape"],
            noise_level=settings["noise_level"],
            min_pdf=settings["min_pdf"],
            decimal_places=settings["decimal_places"],
        )

    def _cancel_invalid_orders(self, curve, mid_price):
        npc_orders = self.order_book.get_orders(trader_id="NPC")
        for order in npc_orders:
            target_exists = order.price in curve
            valid_side = (order.side is Side.BUY and order.price < mid_price) or (
                order.side is Side.SELL and order.price > mid_price
            )
            if not target_exists or not valid_side:
                self.order_book.cancel_order(order.order_id)

    def _fill_missing_liquidity(self, curve, mid_price):
        for price, target_qty in curve.items():
            side = Side.BUY if price < mid_price else Side.SELL
            current_qty = self.order_book.quantity_at_price(price=price, side=side, trader_id="NPC")

            if current_qty == target_qty:
                continue

            if current_qty > 0:
                self.order_book.cancel_orders_at_price(price=price, side=side, trader_id="NPC")

            if target_qty > 0:
                self.order_book.add_limit_order(
                    trader_id="NPC",
                    side=side,
                    quantity=target_qty,
                    price=price,
                )

    def update(self, mid_price, liquidity_profile=None):
        curve = self._build_curve(mid_price, liquidity_profile=liquidity_profile)
        self._cancel_invalid_orders(curve, mid_price)
        self._fill_missing_liquidity(curve, mid_price)
