from flask import Blueprint, jsonify, request


def create_orderbook_blueprint(exchange):
    """Create orderbook blueprint - uses Flask directly, not Flask-RESTful to avoid Content-Type validation"""
    orderbook_bp = Blueprint('orderbook', __name__)
    
    @orderbook_bp.route('/orderbook/<product>')
    def get_orderbook(product):
        levels = request.args.get('levels', 24, type=int)
        snapshot = exchange.get_order_book_snapshot(product_name=product, levels=levels)
        if snapshot is None:
            return jsonify({"error": "Product not found"}), 404
        return jsonify(snapshot), 200
    
    return orderbook_bp
