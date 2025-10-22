# DataShop

Store and fetch all the ins data (dataframe, tensor, ...) in data science project in one shop.

A data management and caching library for Python that provides utilities for data storage, retrieval, and object lifecycle management in data science projects.

## Features

- **DataShop**: A singleton-based data management system for storing and retrieving data
- **DataShopper**: Base class for objects that can interact with DataShop
- **Mixin Classes**: Various mixins for common functionality:
  - `AutoCapInitParamsMixin`: Automatically capture initialization parameters
  - `SingletonMixin`: Implement singleton pattern
  - `YamlMixin`: YAML serialization/deserialization support
  - `LoggerMixin`: Built-in logging functionality

## Installation

```bash
pip install .
```

Or for development:

```bash
pip install -e .
```

## Quick Start

```python
from datashop import DataShop, DataShopper, AutoCapInitParamsMixin, LoggerMixin

# Create a data shopper class
class MyDataShopper(AutoCapInitParamsMixin, LoggerMixin):
    def __init__(self, name: str, value: int):
        self.name = name
        self.value = value

# Create an instance
shopper = MyDataShopper("example", 42)

# Store data in DataShop
shopper.dsp.store_data(key="my_data", data={"result": 123})

# Retrieve data
data = shopper.dsp.fetch_data(key="my_data")
print(data)  # {'result': 123}

# Check if data exists
if shopper.dsp.has_data(key="my_data"):
    print("Data exists!")
```

## Core Components

### DataShop

The main data management singleton that handles data storage and retrieval:

```python
from datashop import DataShop

# Get the DataShop instance
datashop = DataShop()

# Store data for a customer
datashop.set_customer_data("customer_id", "key", {"data": "value"})

# Retrieve data
data = datashop.get_customer_data("customer_id", "key")
```

### DataShopper

Base class for objects that can interact with DataShop:

```python
from datashop import DataShopper

class MyShopper(DataShopper):
    def __init__(self, name: str):
        self.name = name

shopper = MyShopper("test")
# Use shopper.dsp to interact with DataShop
```

### Mixins

#### AutoCapInitParamsMixin

Automatically captures initialization parameters for object reconstruction:

```python
from datashop import AutoCapInitParamsMixin

class MyClass(AutoCapInitParamsMixin):
    def __init__(self, param1: str, param2: int):
        self.param1 = param1
        self.param2 = param2

obj = MyClass("hello", 42)
# Get initialization parameters
params = obj.get_obj_init_kwargs()
# Duplicate the object
new_obj = obj.duplicate()
```

#### SingletonMixin

Implements the singleton pattern:

```python
from datashop import SingletonMixin

class MySingleton(SingletonMixin):
    def __init__(self):
        self.value = 42

# Both instances will be the same
obj1 = MySingleton()
obj2 = MySingleton()
assert obj1 is obj2
```

#### YamlMixin

Adds YAML serialization support:

```python
from datashop import YamlMixin, AutoCapInitParamsMixin

class MyYamlClass(AutoCapInitParamsMixin, YamlMixin):
    def __init__(self, name: str):
        self.name = name

obj = MyYamlClass("test")
yaml_str = obj.get_yaml_string()
print(yaml_str)
```

#### LoggerMixin

Adds built-in logging functionality:

```python
from datashop import LoggerMixin

class MyLoggedClass(LoggerMixin):
    def do_something(self):
        self.logger.info("Doing something...")
        self.logger.warning("This is a warning")
```

## Dependencies

- Python >= 3.8
- pandas >= 1.3.0
- joblib >= 1.0.0
- ruamel.yaml >= 0.17.0

## Optional Dependencies

- `pympler`: For memory profiling (used by DataShop for size calculations)

## Development

To install in development mode:

```bash
pip install -e ".[dev]"
```

This will install the package in editable mode with development dependencies.

## License

MIT License

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.
