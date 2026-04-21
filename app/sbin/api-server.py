from flask import Flask
from flask_restful import Api
from flask_restful_swagger import swagger
import pickle
import os
from dotenv import load_dotenv

from lib.db.database import DatabaseManager
from lib.db.migration import migrate_pickle_to_db
from lib.api.ResetTradersEndpoint import ResetTradersEndpoint
from lib.api.CapitalsEndpoint import CapitalsEndpoint
from lib.api.NormalizedCapitalsEndpoint import NormalizedCapitalsEndpoint
from lib.api.PositionsEndpoint import PositionsEndpoint
from lib.api.PriceEndpoint import PriceEndpoint
from lib.api.PriceResetEndpoint import PriceResetEndpoint
from lib.api.PriceSetterEndpoint import PriceSetterEndpoint
from lib.api.ProductPriceHistoryEndpoint import ProductPriceHistoryEndpoint
from lib.api.ProductsEndpoint import ProductsEndpoint
from lib.api.TradeEndpoint import TradeEndpoint
from lib.api.TradeHistoryEndpoint import TradeHistoryEndpoint
from lib.api.TraderEndpoint import TraderEndpoint
from lib.api.DeleteTraderEndpoint import DeleteTraderEndpoint
from lib.api.TraderQueryEndpoint import TraderQueryEndpoint
from lib.api.TradingEndpoint import TradingEndpoint
from lib.api.OrderBookEndpoint import create_orderbook_blueprint
from lib.exchange.Exchange import Exchange
from apscheduler.schedulers.background import BackgroundScheduler
from lib.api.MarketEventControlEndPoint import MarketEventControlEndPoint #to control market events from the API

API_VERSION_NUMBER = '1.0'
API_VERSION_LABEL = 'v1'
DATA_PATH = os.getenv("DATA_PATH", "")

# Load environment variables
load_dotenv()

# Initialize database
db_manager = DatabaseManager()

def load_exchange():
    """Load exchange data from PostgreSQL (with migration from pickle if needed)"""
    # Try to migrate from pickle files first
    traders, trades = migrate_pickle_to_db(db_manager, DATA_PATH)
    
    if not traders:
        traders = {}
    if not trades:
        trades = []
    
    return Exchange(traders=traders, trades=trades)


try:
    exchange = load_exchange()
except Exception as e:
    print(f"Error loading exchange: {e}")
    exchange = Exchange()


class FlaskApp(object):

    def __init__(self):
        self.app = Flask(__name__)
        custom_errors = {
            'JsonInvalidError': {
                'status': 500,
                'message': 'JSON format not valid'
            },
            'JsonRequiredError': {
                'status': 400,
                'message': 'JSON input required'
            }
        }

        self.api = swagger.docs(Api(self.app, errors=custom_errors), apiVersion=API_VERSION_NUMBER)

        self.api.add_resource(PriceEndpoint, '/price/<string:product>', endpoint='price',
                              resource_class_kwargs={'exchange': exchange})
        self.api.add_resource(TradeEndpoint, '/trade/<string:product>', endpoint='trade',
                              resource_class_kwargs={'exchange': exchange})
        self.api.add_resource(ProductPriceHistoryEndpoint, '/priceHistory/<string:product>', endpoint='priceHistory',
                              resource_class_kwargs={'exchange': exchange})
        self.api.add_resource(PositionsEndpoint, '/positions/<string:trader_id>', endpoint='positions',
                              resource_class_kwargs={'exchange': exchange})
        self.api.add_resource(CapitalsEndpoint, '/capitals', endpoint='currentCapitals',
                              resource_class_kwargs={'exchange': exchange})
        self.api.add_resource(NormalizedCapitalsEndpoint, '/normalizedCapitals', endpoint='normalizedCapitals',
                              resource_class_kwargs={'exchange': exchange})
        self.api.add_resource(ProductsEndpoint, '/productList', endpoint='existing products',
                              resource_class_kwargs={'exchange': exchange})
        self.api.add_resource(TradeHistoryEndpoint, '/tradeHistory', endpoint='tradeHistory',
                              resource_class_kwargs={'exchange': exchange})

        self.api.add_resource(TraderEndpoint, '/trader', endpoint='createTrader',
                              resource_class_kwargs={'exchange': exchange})
        self.api.add_resource(ResetTradersEndpoint, '/resetAllTraders', endpoint='resetAllTraders',
                              resource_class_kwargs={'exchange': exchange})
        self.api.add_resource(DeleteTraderEndpoint, '/deleteTrader', endpoint='deleteTrader',
                              resource_class_kwargs={'exchange': exchange})
        self.api.add_resource(TraderQueryEndpoint, '/traderQuery', endpoint='queryTrader',
                              resource_class_kwargs={'exchange': exchange})
        self.api.add_resource(TradingEndpoint, '/enableTrading', endpoint='enableTrading',
                              resource_class_kwargs={'exchange': exchange})
        self.api.add_resource(PriceSetterEndpoint, '/priceSetter/<string:product>', endpoint='set price impact',
                              resource_class_kwargs={'exchange': exchange})
        self.api.add_resource(PriceResetEndpoint, '/priceReset', endpoint='resetPrice',
                              resource_class_kwargs={'exchange': exchange})
        self.api.add_resource(MarketEventControlEndPoint, '/marketEventControl', endpoint='marketEventControl',
                      resource_class_kwargs={'exchange': exchange})
        
        # Register OrderBook blueprint (uses Flask directly, not Flask-RESTful)
        orderbook_bp = create_orderbook_blueprint(exchange)
        self.app.register_blueprint(orderbook_bp)

    def run(self, *args, **kwargs):
        self.app.config['PROPAGATE_EXCEPTIONS'] = False
        self.app.run(*args, **kwargs)


def run_app(*args, **kwargs):
    app = FlaskApp()
    app.run(*args, **kwargs)


def dump_exchange():
    """Save exchange data to PostgreSQL"""
    print("Saving exchange to PostgreSQL")
    try:
        session = db_manager.get_session()
        
        # Save traders
        for trader_id, trader in exchange.traders.items():
            user_name = getattr(trader, '_user_name', 'Unknown')
            db_manager.save_trader(trader_id, user_name, session)
        
        # Save trades
        for trade in exchange.trades:
            try:
                trader_id = trade._trader._traderId
                side = str(trade._side)
                qty = trade._qty
                pair = str(trade._pair)
                rate = trade._rate
                time = trade._time
                
                db_manager.save_trade(
                    trader_id=trader_id,
                    side=side,
                    quantity=qty,
                    pair=pair,
                    rate=rate,
                    time=time,
                    session=session
                )
            except Exception as e:
                print(f"Error saving trade: {e}")
        
        session.commit()
        session.close()
    except Exception as e:
        print(f"Error saving exchange: {e}")


if os.getenv("RESET_SCORE_ON_STARTUP") == "true":
    exchange.reset_traders()
    exchange.reset_trade_history()
    db_manager.reset_all_data()
    dump_exchange()

scheduler = BackgroundScheduler()
job = scheduler.add_job(dump_exchange, 'interval', minutes=1)
scheduler.start()

exchange.start()

if __name__ == '__main__':
    run_app(debug=False, host='0.0.0.0', port=80)
