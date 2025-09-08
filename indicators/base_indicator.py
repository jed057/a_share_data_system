from abc import ABC, abstractmethod


class BaseIndicator(ABC):
    def __init__(self, config):
        self.config = config

    @abstractmethod
    def calculate(self, df):
        """
        Calculate indicator for given DataFrame.
        Args:
            df: DataFrame with columns [date, open, close, high, low, volume, ...]
        Returns:
            dict: Indicator results
        """
        pass