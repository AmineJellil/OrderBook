from flask import Response
from flask_restful import reqparse, Resource
from flask_restful_swagger import swagger
import json

parser = reqparse.RequestParser()
parser.add_argument('secret')
parser.add_argument('action')  # 'init' or 'trigger'
parser.add_argument('mode')  # 'random' or 'manual'
parser.add_argument('product')  # optional, defaults to 'EURGBP'
parser.add_argument('event_code')  # optional
parser.add_argument('duration_seconds', type=int)  # optional


class MarketEventControlEndPoint(Resource):

    def __init__(self, exchange):
        self.exchange = exchange

    @swagger.operation(
        nickname='marketEventControl',
        responseMessages=[
            {"code": 400, "message": "Input required"},
            {"code": 500, "message": "JSON format not valid"},
        ]
    )
    def post(self):
        """Control market events: init mode or trigger event"""

        args = parser.parse_args()
        secret = args['secret']
        action = args['action']
        product = args.get('product', 'EURGBP')

        # Verify secret
        if secret != self.exchange.SECRET:
            return Response(
                response=json.dumps({"success": False, "message": "Invalid secret"}),
                status=200,
                mimetype="application/json"
            )

        try:
            if action == 'init':
                mode = args['mode']
                if mode not in {'random', 'manual'}:
                    return Response(
                        response=json.dumps({"success": False, "message": "Invalid mode"}),
                        status=200,
                        mimetype="application/json"
                    )
                self.exchange.initialize_market_events_mode(product, mode)
                return Response(
                    response=json.dumps({"success": True, "message": f"Market events mode set to {mode}"}),
                    status=200,
                    mimetype="application/json"
                )

            elif action == 'trigger':
                event_code = args.get('event_code')  # optional
                duration_seconds = args.get('duration_seconds')  # optional
                self.exchange.trigger_market_event(product, event_code, duration_seconds)
                return Response(
                    response=json.dumps({"success": True, "message": "Market event triggered"}),
                    status=200,
                    mimetype="application/json"
                )

            else:
                return Response(
                    response=json.dumps({"success": False, "message": "Invalid action"}),
                    status=200,
                    mimetype="application/json"
                )

        except Exception as e:
            return Response(
                response=json.dumps({"success": False, "message": str(e)}),
                status=200,
                mimetype="application/json"
            )