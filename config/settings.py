from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # Reddit
    reddit_client_id: str = ""
    reddit_client_secret: str = ""
    reddit_user_agent: str = "StockSentimentBot/1.0"

    # Finnhub
    finnhub_api_key: str = ""

    # Database
    database_url: str = "sqlite:///./stock_sentiment.db"

    # Logging
    log_level: str = "INFO"

    # Recommendation thresholds
    buy_threshold: float = 0.65
    sell_threshold: float = 0.35

    # Subreddits to monitor
    subreddits: list[str] = Field(
        default=["wallstreetbets", "stocks", "investing"]
    )

    # Scoring weights (must sum to 1.0)
    weight_sentiment: float = 0.30
    weight_technical: float = 0.35
    weight_fundamental: float = 0.20
    weight_catalyst: float = 0.15

    # How many days back to consider Reddit posts for sentiment
    sentiment_lookback_days: int = 3

    # Top N tickers to fetch news/earnings for
    top_tickers_for_news: int = 20


settings = Settings()
