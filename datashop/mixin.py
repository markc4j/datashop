from typing import (

    Callable,
    Dict,
    ParamSpec,

    Self,
    TypeVar,

)
import threading

import inspect
import copy
from io import StringIO
import logging

import ruamel.yaml
from ruamel.yaml import YAML


__all__ = [
    "AutoCapInitParamsMixin",
    "auto_cap_init_params",
    "SingletonMixin",
    'YamlMixin',
    'LoggerMixin',
]

OBJ_DICT_ATTR_NAME = "__obj_dict"


def ruamel_yaml_register_tuple():
    ruamel.yaml.representer.RoundTripRepresenter.add_representer(
        tuple, ruamel.yaml.representer.Representer.represent_tuple
    )
    ruamel.yaml.constructor.RoundTripConstructor.add_constructor(
        "!!python/tuple", ruamel.yaml.constructor.Constructor.construct_python_tuple
    )


ruamel_yaml_register_tuple()


class YamlMixin:
    """将类的instance变成yaml字符串配置，便于保存和从配置复现"""
    def __init_subclass__(cls) -> None:
        yml = YAML(typ="rt")
        yml.default_flow_style = None
        tag = f"!{cls.__module__}.{cls.__name__}"
        yml.representer.add_representer(cls, cls._to_yaml)
        yml.constructor.add_constructor(tag, cls._from_yaml)

    def get_yaml_string(
        self,
    ) -> str:
        yaml = YAML()
        yaml.indent(sequence=4, offset=2)  # 根据需要设置缩进
        stream = StringIO()
        yaml.dump(self, stream)
        return stream.getvalue()

    @classmethod
    def _to_yaml(cls, representer, node):
        return representer.represent_mapping(
            f"!{cls.__module__}.{cls.__name__}",
            getattr(node, OBJ_DICT_ATTR_NAME)["obj_init_kwargs"],
        )

    @classmethod
    def _from_yaml(cls, constructor, node):
        arguments = list(constructor.construct_yaml_map(node))[0]
        if "kwargs" in arguments:
            kwargs = arguments.pop("kwargs")
        else:
            kwargs = dict()
        return cls(**arguments, **kwargs)


class LoggerMixin:
    @classmethod
    def get_logger_name(cls) -> str:
        name = str(cls)
        import re 
        try:
            return re.findall('<class (.*?)>', name)[0].replace("'", '').replace('"', '')
        except IndexError:
            return name 
    
    @property
    def logger(
        self,
    ) -> logging.Logger:
        cls = type(self)
        if hasattr(cls, '_logger') and getattr(cls, '_logger') is not None:
            return getattr(self, '_logger')
        else:
            logger = logging.getLogger(self.get_logger_name())
            
            if logger.hasHandlers():
                pass
            else:
                console_handler = logging.StreamHandler()
                console_handler.setLevel(logging.INFO)

                file_handler = None

                formatter = logging.Formatter(
                    fmt="\033[38;5;240m[%(asctime)s.%(msecs)03d,%(levelname)s]:\033[0m \033[32m%(message)s\033[0m \033[38;5;240m[at %(filename)s:%(funcName)s:%(lineno)d,logger_name:%(name)s]\033[0m",
                    datefmt="%Y-%m-%d %H:%M:%S",
                )
                console_handler.setFormatter(formatter)
                if file_handler is not None:
                    file_handler.setFormatter(formatter)
                    logger.addHandler(file_handler)

                logger.addHandler(console_handler)
                logger.setLevel(logging.DEBUG)
                setattr(cls, '_logger', logger)
            return logger


class ObjInitDict(dict):
    """should have only TWO keys: ['.type', 'obj_init_kwargs']"""

    def __call__(
        self,
    ):
        assert ".type" in self and "obj_init_kwargs" in self
        obj_init_kwargs: dict = self["obj_init_kwargs"]

        new_obj_init_kwargs = dict()

        def simple_init(v):
            if isinstance(v, ObjInitDict):
                return v()
            else:
                return v

        for k, v in obj_init_kwargs.items():
            if isinstance(v, ObjInitDict):
                new_obj_init_kwargs[k] = v()
            else:
                if isinstance(v, (list, tuple)):
                    new_obj_init_kwargs[k] = type(v)([simple_init(_) for _ in v])
                elif isinstance(v, dict):
                    new_obj_init_kwargs[k] = type(v)(
                        {_k: simple_init(_v) for _k, _v in v.items()}
                    )
                else:
                    new_obj_init_kwargs[k] = v

        return self[".type"](**new_obj_init_kwargs)


class _MetaCaptureInitParams(type):
    def __call__(cls, *args, **kwargs):
        global OBJ_DICT_ATTR_NAME
        # 创建临时实例
        instance = cls.__new__(cls)

        sig = inspect.signature(cls.__init__)
        bound = sig.bind(instance, *args, **kwargs)
        bound.apply_defaults()

        # 保存解析后的参数字典
        init_params = dict(bound.arguments)

        # print(sig.parameters['args'].kind)
        # 查找可变关键字参数（**options）
        self_keyword = None
        var_keyword = None

        for idx, (name, param) in enumerate(sig.parameters.items()):
            if idx == 0:
                self_keyword = name
            if param.kind == param.VAR_KEYWORD:
                var_keyword = name
            if param.kind == param.VAR_POSITIONAL:
                raise ValueError(f"Please remove *{name} in func def or Check if no kwargs in func")
        del init_params[self_keyword]  # 移除 self 参数

        if var_keyword is not None:
            options = init_params.pop(var_keyword)
            init_params.update(options)

        obj_dict = ObjInitDict(
            {".type": cls, "obj_init_kwargs": copy.deepcopy(init_params)}
        )
        setattr(instance, OBJ_DICT_ATTR_NAME, obj_dict)

        cls.__init__(instance, **init_params)
        return instance


class AutoCapInitParamsMixin(metaclass=_MetaCaptureInitParams):
    def get_obj_init_kwargs(
        self,
    ) -> Dict:
        global OBJ_DICT_ATTR_NAME
        init_kwargs: Dict = getattr(self, OBJ_DICT_ATTR_NAME)["obj_init_kwargs"]

        def encode(v: "AutoCapInitParamsMixin"):
            if hasattr(v, "get_obj_init_kwargs"):
                return ObjInitDict(
                    {".type": type(v), "obj_init_kwargs": v.get_obj_init_kwargs()}
                )
            else:
                if isinstance(v, (list, tuple)):
                    return type(v)([encode(_) for _ in v])
                elif isinstance(v, dict):
                    return type(v)({_k: encode(_v) for _k, _v in v.items()})
                else:
                    return v

        return {k: encode(v) for k, v in init_kwargs.items()}

    def get_obj_init_dict(self) -> ObjInitDict:
        return ObjInitDict(
            {".type": type(self), "obj_init_kwargs": self.get_obj_init_kwargs()}
        )

    def duplicate(self) -> Self:
        return self.get_obj_init_dict()()
    
    def __deepcopy__(self, memo):
        if isinstance(self, LoggerMixin):
            self.logger.info(f'calling {type(self)} __deepcopy__')
        return self.duplicate()

    def __repr__(self):
        d = self.get_obj_init_dict()
        from pprint import pformat
        return f'{d['.type']}' + pformat(f'{d['obj_init_kwargs']}')


GET_YAMLY_CLS_HELPER_T = TypeVar("GET_YAMLY_CLS_HELPER_T")
GET_YAMLY_CLS_HELPER_P = ParamSpec("GET_YAMLY_CLS_HELPER_P")


def auto_cap_init_params(
    cls: Callable[GET_YAMLY_CLS_HELPER_P, GET_YAMLY_CLS_HELPER_T] = None,
    *,
    name: str = None,
) -> Callable[GET_YAMLY_CLS_HELPER_P, GET_YAMLY_CLS_HELPER_T]:
    """
    对已有的类，通过这个装饰器来将其变成AutoParamsMixin的子类
    Usage:
    >>> from api.models import GRUClassifier
    >>> MODEL_TYPE = auto_cap_init_params(GRUClassifier, 'MODEL_TYPE')
    """

    def _auto_cap_init_params(
        cls: Callable[GET_YAMLY_CLS_HELPER_P, GET_YAMLY_CLS_HELPER_T],
    ) -> Callable[GET_YAMLY_CLS_HELPER_P, GET_YAMLY_CLS_HELPER_T]:
        nonlocal name
        if name is None:
            name = cls.__name__

        new_cls = type(
            name,
            (cls, AutoCapInitParamsMixin),
            {"get_obj_init_dict": AutoCapInitParamsMixin.get_obj_init_dict},
        )

        # module = inspect.currentframe().f_back.f_globals["__name__"]
        module = cls.__module__
        print(module)
        new_cls.__module__ = module
        return new_cls

    if cls is None:
        return _auto_cap_init_params
    else:
        return _auto_cap_init_params(cls)


class SingletonMixin:
    def __new__(cls, **kwargs):
        if cls.__single_instance is None:
            with cls._lock:
                obj = super().__new__(cls, **kwargs)
                cls.__single_instance = obj
        return cls.__single_instance

    def __init_subclass__(
        cls,
    ):
        if not hasattr(cls, "_lock"):
            cls._lock = threading.Lock()
        if not hasattr(cls, "__single_instance"):
            cls.__single_instance = None
            
    @classmethod        
    def force_reset_instance(cls):
        """强制重置单例类的instance,只能由类本身调用"""
        caller_frame = inspect.currentframe().f_back
        code_ctx = inspect.getframeinfo(caller_frame).code_context
        if not code_ctx or not code_ctx[0]:
            raise ValueError(f'{code_ctx = }')
        code_ctx_str = code_ctx[0].strip()
        assert f'{cls.__name__}.force_reset_instance()' in code_ctx_str, \
            f'instance of {cls} is not allowed to call `force_reset_instance`'
        if issubclass(cls, LoggerMixin):
            cls.logger.warning(f'start running {cls}.force_reset_instance')
        with cls._lock:
            cls.__single_instance = None
        if issubclass(cls, LoggerMixin):
            cls.logger.warning(f'finish running {cls}.force_reset_instance')
        return None

