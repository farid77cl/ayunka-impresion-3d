import logging

# los tests de robustez provocan fallas a propósito; sus logs no son ruido útil
logging.disable(logging.CRITICAL)
