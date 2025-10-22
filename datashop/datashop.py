from collections import defaultdict

from typing import (
    Callable,
    Dict,
    Any,
    List,
    Literal,
    ParamSpec,
    TypeVar,
    Union,
    TypedDict,
)

from pathlib import Path
import sys
import os
import inspect

import joblib
import pandas as pd 

from .mixin import SingletonMixin, LoggerMixin, AutoCapInitParamsMixin, YamlMixin

__all__ = [
    "DataShop",
    "DataShopper",
    "DataShopRegMixin",
    "manually_register_at_datashop",
    "SimpleDataShopper",
]


class DataShop(SingletonMixin, LoggerMixin):
    attrs_need_dump = ["major_dataset", "minor_dataset"]

    def __init__(
        self,
    ) -> None:
        super().__init__()

        if not hasattr(self, "major_dataset"):  # major data for the ins
            self.major_dataset: Dict[str, Any] = dict()
        if not hasattr(self, "minor_dataset"):  # custom data for the ins
            self.minor_dataset: Dict[str, Dict[str, Any]] = dict()
        if not hasattr(self, "num_times_called"):
            self._reset_func_call_log()
        if not hasattr(self, '_get_size_func'):
            try:
                from pympler import asizeof
                _get_size_func = asizeof.asizeof
            except ModuleNotFoundError:
                self.logger.info('Failed to from pympler import asizeof')
                self.logger.info('使用 sys.getsizeof')
                _get_size_func = sys.getsizeof
            self._get_size_func = _get_size_func

    def _reset_func_call_log(self):
        need_log_functions = [
            "has_instance_data",
            "get_instance_data",
            "set_instance_data",
            "del_instance_data",
        ]
        self.num_times_called = {
            k: defaultdict(lambda: defaultdict(int)) for k in need_log_functions
        }

    def _logging_func_call(self, function_name, ins_identifier, minor_key) -> None:
        self.num_times_called[function_name][ins_identifier][minor_key] += 1

    @staticmethod
    def check_ins_identifier(ins_identifier: Union[str, "DataShopper"]):
        if isinstance(ins_identifier, DataShopRegMixin):
            ins_identifier = ins_identifier.get_id_at_datashop()
        assert isinstance(ins_identifier, str)
        return ins_identifier

    def handover_customer_data(self, old_customer, new_customer):
        """交接数据，旧customer的数据全部给新customer，并且旧customer移出datashop"""
        old_customer = self.check_ins_identifier(old_customer)
        new_customer = self.check_ins_identifier(new_customer)
        for dataset_name in ["major_dataset", "minor_dataset"]:
            root_dataset = getattr(self, dataset_name)
            try:
                root_dataset[new_customer] = root_dataset.pop(old_customer)
            except KeyError:
                pass

    def pack_customer(
        self, ins_identifier, pop_this_customer_out: bool = False
    ) -> "DSCDataDict":
        """把datashop该customer的数据整合在一起, 返回一个dict"""
        ins_identifier = self.check_ins_identifier(ins_identifier)
        if pop_this_customer_out:
            fetch_func = "pop"
        else:
            fetch_func = "get"
        try:
            major_d = getattr(getattr(self, "major_dataset"), fetch_func)(
                ins_identifier
            )
        except KeyError:
            major_d = None

        try:
            minor_d = getattr(getattr(self, "minor_dataset"), fetch_func)(
                ins_identifier
            )
        except KeyError:
            minor_d = None

        return {ins_identifier: {"major_dataset": major_d, "minor_dataset": minor_d}}

    def pop_customer_out(self, ins_identifier) -> "DSCDataDict":
        """通过 pop 的方式，把datashop该customer的数据整合在一起, 返回一个dict
        注意：进行此操作后，datashop中不再有该customer的数据"""
        return self.pack_customer(ins_identifier, pop_this_customer_out=True)
    
    def summary_one_customer_all_keys(self, ins_identifier) -> List[Union[None, str]]:
        res = []
        ins_identifier = self.check_ins_identifier(ins_identifier)
        if ins_identifier in self.major_dataset:
            res.append(None)
        if ins_identifier in self.minor_dataset:
            res += list(self.minor_dataset[ins_identifier].keys())
        return res
    
    def summary_all_customer_all_keys(self) -> Dict[str, List[Union[None, str]]]:
        ins_identifier_list = list(
            set(
                list(getattr(self, "major_dataset").keys())
                + list(getattr(self, "minor_dataset").keys())
            )
        )
        res = dict()
        for ins_identifier in ins_identifier_list:
            res[ins_identifier] = self.summary_one_customer_all_keys(ins_identifier)
        return res

    def summary_customer_names(self) -> Dict[str, Dict[str, List[str]]]:
        """返回 datashop 中所有 customer 的 identifier string
        （按照customer的类名进行聚合，即同一类的不同customer的identifier string放在一起）
        
        Example Output: 
            {'major_dataset': defaultdict(list, {}),
            'minor_dataset': defaultdict(list,
             {'__main__.Overview': ["__main__.Overview@@{'log_time': '2025-07-10'}",
               "__main__.Overview@@{'log_time': '2025-07-09'}",
               "__main__.Overview@@{'log_time': '2025-07-11'}",
               "__main__.Overview@@{'log_time': '2025-07-14'}",
               "__main__.Overview@@{'log_time': '2025-07-15'}"]})}
        
        """

        def _summary_dataset(dataset_name: str):
            customers = list(getattr(self, dataset_name).keys())
            cls_dict = defaultdict(list)
            for _idx, _customer_str in enumerate(customers):
                _cls_str = DataShopRegMixin.get_cls_str_using_id_at_datashop(
                    _customer_str
                )
                cls_dict[_cls_str].append(_customer_str)
            return cls_dict

        return {
            "major_dataset": _summary_dataset("major_dataset"),
            "minor_dataset": _summary_dataset("minor_dataset"),
        }

    def summary_all_customer_all_data(self) -> "pd.DataFrame":
        ins_identifier_list = list(
            set(
                list(getattr(self, "major_dataset").keys())
                + list(getattr(self, "minor_dataset").keys())
            )
        )
        res = []
        for ins_identifier in ins_identifier_list:
            res.append(self.summary_one_customer_all_data(ins_identifier))
        if res:
            return pd.concat(res, axis=0)
        else:
            return None

    def summary_one_customer_all_data(self, ins_identifier) -> "pd.DataFrame":
        ins_identifier = self.check_ins_identifier(ins_identifier)
        _get_size_func = self._get_size_func

        size_s = (
            {None: _get_size_func(self.major_dataset[ins_identifier])}
            if ins_identifier in self.major_dataset
            else dict()
        )
        size_s.update(
            {
                k: _get_size_func(v)
                for k, v in self.minor_dataset[ins_identifier].items()
            }
            if ins_identifier in self.minor_dataset
            else dict()
        )

        type_s = (
            {None: type(self.major_dataset[ins_identifier])}
            if ins_identifier in self.major_dataset
            else dict()
        )
        type_s.update(
            {k: type(v) for k, v in self.minor_dataset[ins_identifier].items()}
            if ins_identifier in self.minor_dataset
            else dict()
        )

        summary_table = pd.DataFrame(
            {
                **{"size(byte)": pd.Series(size_s)},
                **{"type": pd.Series(type_s)},
                **{
                    f"#called:{func_name}": pd.Series(data[ins_identifier], dtype=int)
                    for func_name, data in self.num_times_called.items()
                },
            }
        )
        summary_table = summary_table.reindex(pd.Series(size_s).index)
        summary_table["major_key"] = ins_identifier
        summary_table.index.name = "minor_key"
        summary_table = summary_table.reset_index().set_index(
            ["major_key", "minor_key"]
        )

        return summary_table

    def to_pickle(self, folder):
        folder = Path(folder)
        os.makedirs(folder, exist_ok=True)
        for name in self.attrs_need_dump:
            joblib.dump(getattr(self, name), folder / f"{name}.joblib", compress=True)

    def merge_dsc_data_dict(
        self,
        dsc_data_dict: "DSCDataDict",
        mode: Literal["direct_update", "skip_existing"],
    ):
        DataShop()
        for ins_identifier, inner_data_dict in dsc_data_dict.items():
            for name, data in inner_data_dict.items():
                root_dataset = getattr(self, name)
                if mode == "direct_update":
                    root_dataset[ins_identifier] = data
                elif mode == "skip_existing":
                    if name == "major_dataset":
                        if ins_identifier not in root_dataset:
                            root_dataset[ins_identifier] = data
                        else:
                            pass
                    elif name == "minor_dataset":
                        if ins_identifier not in root_dataset:
                            root_dataset[ins_identifier] = data
                        else:
                            for key in data:
                                if key not in root_dataset[ins_identifier]:
                                    root_dataset[ins_identifier][key] = data[key]

                    else:
                        raise KeyError(f"unknown dataset {name = }")

                else:
                    raise NotImplementedError(f"{mode = }")

    def from_pickle(
        self, folder, mode: Literal["replace", "update", "update_not_exist"] = "update"
    ):
        DataShop()  # in case the datashop is never initialized
        folder = Path(folder)
        for name in self.attrs_need_dump:
            data_dict = joblib.load(folder / f"{name}.joblib")
            if mode == "replace":
                setattr(self, name, data_dict)
            elif mode == "update":
                getattr(self, name).update(data_dict)
            elif mode == "update_not_exist":
                if name == "major_dataset":
                    for key, data in data_dict.items():
                        if key not in getattr(self, name):
                            getattr(self, name)[key] = data
                        else:
                            pass
                elif name == "minor_dataset":
                    for key, data in data_dict.items():
                        if key not in getattr(self, name):
                            getattr(self, name)[key] = data
                        else:
                            current_dict = getattr(self, name)[key]
                            for _key, _data in data.items():
                                if _key not in current_dict:
                                    current_dict[_key] = _data
                                else:
                                    pass
            else:
                raise NotImplementedError(f"{mode = }")

    def has_customer_data(self, ins_identifier, minor_key):
        ins_identifier = self.check_ins_identifier(ins_identifier)
        self._logging_func_call(
            function_name="has_instance_data",
            ins_identifier=ins_identifier,
            minor_key=minor_key,
        )

        if minor_key is None:
            return ins_identifier in self.major_dataset
        else:
            if ins_identifier not in self.minor_dataset:
                return False
            else:
                return minor_key in self.minor_dataset[ins_identifier]

    def get_customer_data(self, ins_identifier, minor_key):
        ins_identifier = self.check_ins_identifier(ins_identifier)
        self._logging_func_call(
            function_name="get_instance_data",
            ins_identifier=ins_identifier,
            minor_key=minor_key,
        )
        if minor_key is None:
            return self.major_dataset[ins_identifier]
        else:
            return self.minor_dataset[ins_identifier][minor_key]

    def set_customer_data(self, ins_identifier, minor_key, data):
        ins_identifier = self.check_ins_identifier(ins_identifier)
        self._logging_func_call(
            function_name="set_instance_data",
            ins_identifier=ins_identifier,
            minor_key=minor_key,
        )
        if minor_key is None:
            self.major_dataset[ins_identifier] = data
        else:
            if ins_identifier not in self.minor_dataset:
                self.minor_dataset[ins_identifier] = {}
            self.minor_dataset[ins_identifier][minor_key] = data

    def del_customer_data(self, ins_identifier, minor_key):
        ins_identifier = self.check_ins_identifier(ins_identifier)
        self._logging_func_call(
            function_name="del_instance_data",
            ins_identifier=ins_identifier,
            minor_key=minor_key,
        )
        if minor_key is None:
            try:
                self.major_dataset.pop(ins_identifier)
            except KeyError:
                pass
        else:
            if ins_identifier not in self.minor_dataset:
                pass
            else:
                try:
                    self.minor_dataset[ins_identifier].pop(minor_key)
                except KeyError:
                    pass
                


class DSCInnerDataDict(TypedDict):
    """某个DataShopper的数据单独拿出来, 不包含该DataShopper的id_str"""
    major_dict: Any
    minor_dict: Dict[Any, Any]


DSCDataDict = Dict[str, DSCInnerDataDict] # key:某个DataShopper的id_str; value:该DataShopper的数据


class _DSC_Protocol:
    def __init__(_self, dsc: 'DataShopRegMixin'):
        _self.real_dsc = dsc
    def summary_stored_data(_self):
        return DataShop().summary_one_customer_all_data(_self.real_dsc)
    def all_keys(_self) -> List[Union[None, str]]:
        return DataShop().summary_one_customer_all_keys(_self.real_dsc)
    def fetch_all_data(_self) -> DSCDataDict:
        return DataShop().pack_customer(_self.real_dsc, pop_this_customer_out=False)
    
    def pop_all_data(_self) -> DSCDataDict:
        """dangerous"""
        return DataShop().pack_customer(_self.real_dsc, pop_this_customer_out=True)
    
    def pack_all_data(_self) -> DSCDataDict:
        return _self.fetch_all_data()
    
    def store_data(_self, key=None, *, data):
        return DataShop().set_customer_data(
            ins_identifier=_self.real_dsc, minor_key=key, data=data
        )

    def has_data(_self, key=None) -> bool:
        return DataShop().has_customer_data(ins_identifier=_self.real_dsc, minor_key=key)

    def fetch_data(_self, key=None):
        return DataShop().get_customer_data(ins_identifier=_self.real_dsc, minor_key=key)

    def borrow_data(_self, other: "DataShopRegMixin", key=None):
        return other.fetch_data(key=key)

    def try_fetch_data_except_calculate(
        _self, key=None, *, eval_str: str = None, force_eval_and_set_data: bool = False
    ):
        if force_eval_and_set_data or (
            eval_str is not None and not _self.has_data(key=key)
        ):
            outer_frame = inspect.stack()[1].frame
            data = eval(eval_str, outer_frame.f_globals, outer_frame.f_locals)
            _self.store_data(key=key, data=data)

        return _self.fetch_data(key=key)

    def remove_data(_self, key=None):
        return DataShop().del_customer_data(ins_identifier=_self.real_dsc, minor_key=key)


class DataShopRegMixin:
    _connection_str = "@@"
    
    @property
    def dsp(self):
        """datashop protocal"""
        return _DSC_Protocol(self)
        
    def get_id_at_datashop(self):
        explicit_id_attr_name = "__explicit_id_at_datashop"
        connection_str = self._connection_str
        if hasattr(self, explicit_id_attr_name) and getattr(
            self, explicit_id_attr_name
        ):
            attribute_str = "".join(
                [
                    f"__{k}={getattr(self, k)}"
                    if not isinstance(getattr(self, k), DataShopRegMixin)
                    else f"__{k}={getattr(self, k).get_id_at_datashop()}"
                    for k in getattr(self, explicit_id_attr_name)
                ]
            )
        else:
            attribute_str = str(self.get_obj_init_kwargs())
        cls = type(self)
        cls_str = f"{cls.__module__}.{cls.__name__}"
        return f"{cls_str}{connection_str}{attribute_str}"

    @classmethod
    def get_cls_str_using_id_at_datashop(cls, id_str: str):
        """从id_at_datashop中推测cls的名称"""
        connection_str = cls._connection_str
        return id_str.split(connection_str)[0]


class DataShopper(AutoCapInitParamsMixin, 
                       DataShopRegMixin, 
                       YamlMixin, 
                       LoggerMixin):
    ...


REGISTER_AT_DATASHOP_HELPER_T = TypeVar("REGISTER_AT_DATASHOP_HELPER_T")
REGISTER_AT_DATASHOP_HELPER_P = ParamSpec("REGISTER_AT_DATASHOP_HELPER_P")
    
def manually_register_at_datashop(explicit_id: list = None):
    """默认来说，DataShopper是 AutoParamsMixin的子类，
    直接按照 init params dict 作为在 datashop 中的识别字符串。
    但是也可以来指定explicit_id（必须是 self 的属性），按照这些 explicit_id来构造识别字符串,
    用法： 
    @manually_register_at_datashop
    class A(DataShopRegMixin):
        ...
    """

    def wrapper(
        cls: Callable[REGISTER_AT_DATASHOP_HELPER_P, REGISTER_AT_DATASHOP_HELPER_T],
    ) -> Callable[REGISTER_AT_DATASHOP_HELPER_P, REGISTER_AT_DATASHOP_HELPER_T]:
        if not explicit_id:
            raise ValueError(
                "Please manually assign which attributes are used to identify datashop's customer"
            )
        else:
            cls.__explicit_id_at_datashop = explicit_id
        return cls

    return wrapper


@manually_register_at_datashop(['name'])
class SimpleDataShopper(DataShopRegMixin):
    def __init__(self, name: str):
        self.name = name