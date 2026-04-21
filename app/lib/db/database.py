import os
import uuid
from datetime import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from lib.db.models import Base, TraderModel, TradeModel, InventoryModel


class DatabaseManager:
    """Manages database connection and operations"""

    def __init__(self, database_url: str = None):
        """Initialize database manager with connection URL"""
        if database_url is None:
            database_url = os.getenv(
                'DATABASE_URL',
                'postgresql://user:password@localhost:5432/orderbook'
            )
        
        self.engine = create_engine(database_url, echo=False)
        self.SessionLocal = sessionmaker(bind=self.engine)
        self.create_tables()

    def create_tables(self):
        """Create all tables in the database"""
        Base.metadata.create_all(self.engine)
        print("Database tables created/verified")

    def get_session(self) -> Session:
        """Get a new database session"""
        return self.SessionLocal()

    def load_traders(self) -> dict:
        """Load all traders from database and return as dict {trader_id: Trader}"""
        session = self.get_session()
        try:
            trader_models = session.query(TraderModel).all()
            traders_dict = {}
            
            # Convert DB models to original Trader format
            # This will be adapted based on actual Trader class structure
            for trader_model in trader_models:
                traders_dict[trader_model.trader_id] = trader_model
            
            return traders_dict
        finally:
            session.close()

    def load_trades(self) -> list:
        """Load all trades from database and return as list"""
        session = self.get_session()
        try:
            trade_models = session.query(TradeModel).order_by(TradeModel.time).all()
            # Convert DB models to original Trade format
            # This will be adapted based on actual Trade class structure
            return trade_models
        finally:
            session.close()

    def save_trader(self, trader_id: str, user_name: str, session: Session = None):
        """Save a trader to database"""
        if session is None:
            session = self.get_session()
            close_session = True
        else:
            close_session = False

        try:
            # Check if trader already exists
            existing = session.query(TraderModel).filter(
                TraderModel.trader_id == trader_id
            ).first()

            if existing is None:
                trader_model = TraderModel(
                    trader_id=trader_id,
                    user_name=user_name
                )
                session.add(trader_model)
            else:
                existing.user_name = user_name

            session.commit()
        finally:
            if close_session:
                session.close()

    def save_trade(self, trader_id: str, side: str, quantity: float, 
                   pair: str, rate: float, time: datetime, session: Session = None):
        """Save a trade to database"""
        if session is None:
            session = self.get_session()
            close_session = True
        else:
            close_session = False

        try:
            trade_model = TradeModel(
                trade_id=str(uuid.uuid4()),
                trader_id=trader_id,
                side=side,
                quantity=quantity,
                pair=pair,
                rate=rate,
                time=time
            )
            session.add(trade_model)
            session.commit()
        finally:
            if close_session:
                session.close()

    def save_inventory_snapshot(self, trader_id: str, currency: str, amount: float, session: Session = None):
        """Save inventory snapshot for audit trail"""
        if session is None:
            session = self.get_session()
            close_session = True
        else:
            close_session = False

        try:
            inventory = InventoryModel(
                inventory_id=str(uuid.uuid4()),
                trader_id=trader_id,
                currency=currency,
                amount=amount
            )
            session.add(inventory)
            session.commit()
        finally:
            if close_session:
                session.close()

    def reset_all_data(self):
        """Reset all data in database (use with caution)"""
        session = self.get_session()
        try:
            session.query(InventoryModel).delete()
            session.query(TradeModel).delete()
            session.query(TraderModel).delete()
            session.commit()
            print("All data reset")
        finally:
            session.close()
