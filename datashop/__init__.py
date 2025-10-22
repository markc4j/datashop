"""
DataShop - Store and fetch all the ins data (dataframe, tensor, ...) in data science project in one shop

This package provides utilities for data management, caching, and object lifecycle management
in data science projects.
"""

__version__ = "0.1.0"
__author__ = "markc4j"
__email__ = "markc4j@example.com"

from .datashop import (
    DataShop, DataShopper, DataShopRegMixin, manually_register_at_datashop,
    SimpleDataShopper
    )

from .mixin import (
    AutoCapInitParamsMixin,
    SingletonMixin,
    YamlMixin,
    LoggerMixin,
    auto_cap_init_params,
)

__all__ = [
    # DataShop core classes
    "DataShop",
    "DataShopper", 
    "DataShopRegMixin",
    "manually_register_at_datashop",
    "SimpleDataShopper",
    # Mixin classes
    "AutoCapInitParamsMixin",
    "SingletonMixin",
    "YamlMixin",
    "LoggerMixin",
    "auto_cap_init_params",
]

