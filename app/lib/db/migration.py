"""
Migration script: Move from Pickle files to PostgreSQL
"""
import os
import pickle
from lib.db.database import DatabaseManager
from lib.models.exchange.Trader import Trader


def migrate_pickle_to_db(db_manager: DatabaseManager, data_path: str = ""):
    """Migrate existing pickle data to PostgreSQL"""
    traders = {}
    trades = []

    # Try to load from pickle files
    try:
        traders_file = os.path.join(data_path, 'traders.txt')
        if os.path.exists(traders_file):
            with open(traders_file, 'rb') as f:
                traders = pickle.load(f)
                print(f"Loaded {len(traders)} traders from pickle")
    except Exception as e:
        print(f"Could not load traders from pickle: {e}")

    try:
        trades_file = os.path.join(data_path, 'trades.txt')
        if os.path.exists(trades_file):
            with open(trades_file, 'rb') as f:
                trades = pickle.load(f)
                print(f"Loaded {len(trades)} trades from pickle")
    except Exception as e:
        print(f"Could not load trades from pickle: {e}")

    # Save to PostgreSQL
    if traders or trades:
        print("Migrating data to PostgreSQL...")
        session = db_manager.get_session()
        try:
            # Save traders
            for trader_id, trader in traders.items():
                user_name = getattr(trader, '_user_name', 'Unknown')
                db_manager.save_trader(trader_id, user_name, session)

            # Save trades
            for trade in trades:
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
            print("Migration complete!")
        except Exception as e:
            session.rollback()
            print(f"Migration error: {e}")
        finally:
            session.close()

    return traders, trades
