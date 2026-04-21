from sqlalchemy import Column, String, Float, DateTime, ForeignKey, create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime

Base = declarative_base()


class TraderModel(Base):
    """SQLAlchemy model for Trader"""
    __tablename__ = 'traders'

    trader_id = Column(String(32), primary_key=True)
    user_name = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationship to trades
    trades = relationship("TradeModel", back_populates="trader")

    def __repr__(self):
        return f"<TraderModel(trader_id='{self.trader_id}', user_name='{self.user_name}')>"


class TradeModel(Base):
    """SQLAlchemy model for Trade"""
    __tablename__ = 'trades'

    trade_id = Column(String(36), primary_key=True)  # UUID
    trader_id = Column(String(32), ForeignKey('traders.trader_id'), nullable=False)
    side = Column(String(10), nullable=False)  # 'Buy' or 'Sell'
    quantity = Column(Float, nullable=False)
    pair = Column(String(20), nullable=False)  # 'EURGBP'
    rate = Column(Float, nullable=False)
    time = Column(DateTime, nullable=False)

    # Relationship to trader
    trader = relationship("TraderModel", back_populates="trades")

    def __repr__(self):
        return f"<TradeModel(trade_id='{self.trade_id}', trader_id='{self.trader_id}', side='{self.side}')>"


class InventoryModel(Base):
    """SQLAlchemy model for Trader Inventory (for audit trail)"""
    __tablename__ = 'inventory'

    inventory_id = Column(String(36), primary_key=True)  # UUID
    trader_id = Column(String(32), ForeignKey('traders.trader_id'), nullable=False)
    currency = Column(String(10), nullable=False)  # 'EUR', 'GBP'
    amount = Column(Float, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<InventoryModel(trader_id='{self.trader_id}', currency='{self.currency}', amount={self.amount})>"
