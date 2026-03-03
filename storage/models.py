from datetime import datetime, timezone
from sqlalchemy import (
    Column, String, Integer, Float, BigInteger, Boolean,
    Text, DateTime, ForeignKey, UniqueConstraint, Index
)
from sqlalchemy.orm import DeclarativeBase, relationship


def utcnow():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Post(Base):
    __tablename__ = "posts"

    id = Column(String, primary_key=True)          # Reddit post/comment ID
    subreddit = Column(String, nullable=False)
    title = Column(Text, nullable=False)
    selftext = Column(Text)
    author = Column(String)
    score = Column(Integer, default=0)             # Upvotes
    upvote_ratio = Column(Float)
    num_comments = Column(Integer)
    created_utc = Column(DateTime(timezone=True), nullable=False)
    fetched_at = Column(DateTime(timezone=True), default=utcnow)
    post_type = Column(String, default="post")     # "post" or "comment"

    mentions = relationship("Mention", back_populates="post", cascade="all, delete-orphan")
    sentiment_scores = relationship("SentimentScore", back_populates="post", cascade="all, delete-orphan")


class Mention(Base):
    __tablename__ = "mentions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    post_id = Column(String, ForeignKey("posts.id", ondelete="CASCADE"), nullable=False)
    ticker = Column(String, nullable=False)
    mention_count = Column(Integer, default=1)
    context_snippet = Column(String(200))
    mentioned_at = Column(DateTime(timezone=True), nullable=False)

    post = relationship("Post", back_populates="mentions")

    __table_args__ = (
        Index("ix_mentions_ticker_time", "ticker", "mentioned_at"),
    )


class SentimentScore(Base):
    __tablename__ = "sentiment_scores"

    id = Column(Integer, primary_key=True, autoincrement=True)
    source_type = Column(String, nullable=False)   # "reddit" or "news"
    source_id = Column(String, nullable=False)     # post_id or news article id
    post_id = Column(String, ForeignKey("posts.id", ondelete="CASCADE"), nullable=True)
    ticker = Column(String, nullable=False)
    model_used = Column(String, nullable=False)    # "vader", "finbert", "ensemble"
    compound_score = Column(Float, nullable=False) # -1.0 to +1.0
    positive = Column(Float)
    negative = Column(Float)
    neutral = Column(Float)
    post_score = Column(Integer)                   # Reddit upvotes for weighting
    scored_at = Column(DateTime(timezone=True), default=utcnow)

    post = relationship("Post", back_populates="sentiment_scores")

    __table_args__ = (
        Index("ix_sentiment_ticker_time", "ticker", "scored_at"),
    )


class StockPrice(Base):
    __tablename__ = "stock_prices"

    ticker = Column(String, primary_key=True)
    price_date = Column(DateTime(timezone=True), primary_key=True)
    open_price = Column(Float)
    high_price = Column(Float)
    low_price = Column(Float)
    close_price = Column(Float, nullable=False)
    adj_close = Column(Float)
    volume = Column(BigInteger)


class Fundamental(Base):
    __tablename__ = "fundamentals"

    ticker = Column(String, primary_key=True)
    company_name = Column(String)
    sector = Column(String)
    industry = Column(String)
    market_cap = Column(BigInteger)
    pe_ratio = Column(Float)
    forward_pe = Column(Float)
    eps_ttm = Column(Float)
    revenue_ttm = Column(BigInteger)
    profit_margin = Column(Float)
    week_52_high = Column(Float)
    week_52_low = Column(Float)
    shares_outstanding = Column(BigInteger)
    current_price = Column(Float)
    fetched_at = Column(DateTime(timezone=True), default=utcnow)


class TechnicalIndicator(Base):
    __tablename__ = "technical_indicators"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ticker = Column(String, nullable=False)
    computed_at = Column(DateTime(timezone=True), default=utcnow)
    sma_20 = Column(Float)
    sma_50 = Column(Float)
    sma_200 = Column(Float)
    rsi_14 = Column(Float)
    macd_line = Column(Float)
    macd_signal = Column(Float)
    macd_histogram = Column(Float)
    bb_upper = Column(Float)
    bb_lower = Column(Float)
    bb_middle = Column(Float)
    volume_sma_20 = Column(Float)
    volume_ratio = Column(Float)       # current volume / 20-day avg
    price_vs_52w_high = Column(Float)  # % below 52-week high
    trend_slope_30d = Column(Float)    # linear regression slope of close prices

    __table_args__ = (
        Index("ix_tech_ticker_time", "ticker", "computed_at"),
    )


class EarningsEvent(Base):
    __tablename__ = "earnings_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ticker = Column(String, nullable=False)
    report_date = Column(DateTime(timezone=True), nullable=False)
    fiscal_quarter = Column(String)
    eps_estimate = Column(Float)
    eps_actual = Column(Float)          # NULL if upcoming
    revenue_estimate = Column(BigInteger)
    revenue_actual = Column(BigInteger) # NULL if upcoming
    report_time = Column(String)        # "BMO", "AMC", "TNS"
    fetched_at = Column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (
        UniqueConstraint("ticker", "report_date", name="uq_earnings_ticker_date"),
    )


class NewsArticle(Base):
    __tablename__ = "news_articles"

    id = Column(String, primary_key=True)          # Finnhub article ID
    ticker = Column(String, nullable=False)
    headline = Column(Text, nullable=False)
    summary = Column(Text)
    source = Column(String)
    article_url = Column(Text)
    published_at = Column(DateTime(timezone=True), nullable=False)
    fetched_at = Column(DateTime(timezone=True), default=utcnow)
    finbert_processed = Column(Boolean, default=False)

    __table_args__ = (
        Index("ix_news_ticker_time", "ticker", "published_at"),
    )


class Recommendation(Base):
    __tablename__ = "recommendations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ticker = Column(String, nullable=False)
    generated_at = Column(DateTime(timezone=True), default=utcnow)
    signal = Column(String, nullable=False)        # "BUY", "HOLD", "SELL"
    confidence = Column(Float, nullable=False)     # 0.0 to 1.0
    composite_score = Column(Float, nullable=False)
    sentiment_score = Column(Float)
    technical_score = Column(Float)
    fundamental_score = Column(Float)
    catalyst_score = Column(Float)
    mention_count_24h = Column(Integer)
    rationale = Column(Text)

    __table_args__ = (
        Index("ix_rec_ticker_time", "ticker", "generated_at"),
    )


class TickerValidationCache(Base):
    """Persisted cache to avoid repeated yfinance validation calls."""
    __tablename__ = "ticker_validation_cache"

    ticker = Column(String, primary_key=True)
    is_valid = Column(Boolean, nullable=False)
    checked_at = Column(DateTime(timezone=True), default=utcnow)
