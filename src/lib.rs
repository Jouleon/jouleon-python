//! Native part of the Python package `jouleon` (imported as `jouleon._jouleon`).
//!
//! It maps the shared tool definitions of [`jouleon_ai::tools`] 1:1 onto Python: [`tools`] lists
//! [`jouleon_ai::tools::specs`] and [`call`] runs [`jouleon_ai::tools::call`]. Arguments and
//! results cross the boundary as JSON values (`serde_json::Value` <-> `dict`/`list`/`str`/
//! `float`/`int`/`bool`/`None`). No physics and no tool logic live here (AGENTS.md rules 1 and 2):
//! numbers are passed through unchanged, units are those of the tool schemas (SI, °C).
//!
//! The Python wrapper (`python/jouleon/__init__.py`) adds one keyword-argument function per tool.

use pyo3::exceptions::{PyTypeError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::{PyBool, PyDict, PyFloat, PyInt, PyList, PyString, PyTuple};
use serde_json::{Map, Number, Value};

pyo3::create_exception!(
    jouleon,
    ToolError,
    PyValueError,
    "A Jouleon tool rejected its input or failed (unknown tool, missing or invalid argument, core error such as thermal runaway). The message is the tool's error message."
);

/// Largest nesting depth of arguments converted from Python (guards against cyclic containers).
const MAX_DEPTH: usize = 64;

/// Converts a Python object into a JSON value.
///
/// Accepted: `None`, `bool`, `int` (fits in i64 or u64), `float` (finite), `str`, `list`/`tuple`,
/// `dict` with `str` keys, and any other object that converts to an integer (`__index__`) or a
/// float (`__float__`), such as NumPy scalars. Anything else raises `TypeError`; a non-finite
/// float raises `ValueError` (JSON has no NaN or infinity).
fn to_json(obj: &Bound<'_, PyAny>, depth: usize) -> PyResult<Value> {
    if depth > MAX_DEPTH {
        return Err(PyValueError::new_err(
            "arguments are nested too deeply (cyclic container?)",
        ));
    }
    if obj.is_none() {
        return Ok(Value::Null);
    }
    // bool before int: Python's bool is a subclass of int.
    if let Ok(b) = obj.cast::<PyBool>() {
        return Ok(Value::Bool(b.is_true()));
    }
    if obj.is_instance_of::<PyInt>() {
        return int_to_json(obj);
    }
    if let Ok(f) = obj.cast::<PyFloat>() {
        return float_to_json(f.value());
    }
    if let Ok(s) = obj.cast::<PyString>() {
        return Ok(Value::String(s.to_cow()?.into_owned()));
    }
    if let Ok(d) = obj.cast::<PyDict>() {
        let mut map = Map::new();
        for (k, v) in d.iter() {
            let key = k.cast::<PyString>().map_err(|_| {
                PyTypeError::new_err(format!("argument keys must be str, got {}", type_name(&k)))
            })?;
            map.insert(key.to_cow()?.into_owned(), to_json(&v, depth + 1)?);
        }
        return Ok(Value::Object(map));
    }
    if let Ok(l) = obj.cast::<PyList>() {
        return l.iter().map(|v| to_json(&v, depth + 1)).collect();
    }
    if let Ok(t) = obj.cast::<PyTuple>() {
        return t.iter().map(|v| to_json(&v, depth + 1)).collect();
    }
    // Number-like objects that are not int/float subclasses (e.g. numpy.int64).
    if obj.hasattr("__index__")? {
        return int_to_json(obj);
    }
    if let Ok(f) = obj.extract::<f64>() {
        return float_to_json(f);
    }
    Err(PyTypeError::new_err(format!(
        "cannot pass a {} to a tool (use dict, list, str, float, int, bool or None)",
        type_name(obj)
    )))
}

fn int_to_json(obj: &Bound<'_, PyAny>) -> PyResult<Value> {
    if let Ok(i) = obj.extract::<i64>() {
        return Ok(Value::from(i));
    }
    if let Ok(u) = obj.extract::<u64>() {
        return Ok(Value::from(u));
    }
    Err(PyValueError::new_err(format!(
        "integer {obj} is out of range for a tool argument"
    )))
}

fn float_to_json(f: f64) -> PyResult<Value> {
    Number::from_f64(f).map(Value::Number).ok_or_else(|| {
        PyValueError::new_err(format!(
            "tool arguments must be finite numbers, got {f} (JSON has no NaN or infinity)"
        ))
    })
}

fn type_name(obj: &Bound<'_, PyAny>) -> String {
    obj.get_type()
        .name()
        .map(|n| n.to_string())
        .unwrap_or_else(|_| "object".to_owned())
}

/// Converts a JSON value into a Python object: `null` -> `None`, numbers -> `int` (if integral
/// in JSON) or `float`, arrays -> `list`, objects -> `dict`.
fn to_py<'py>(py: Python<'py>, v: &Value) -> PyResult<Bound<'py, PyAny>> {
    Ok(match v {
        Value::Null => py.None().into_bound(py),
        Value::Bool(b) => PyBool::new(py, *b).to_owned().into_any(),
        Value::Number(n) => {
            if let Some(i) = n.as_i64() {
                i.into_pyobject(py)?.into_any()
            } else if let Some(u) = n.as_u64() {
                u.into_pyobject(py)?.into_any()
            } else {
                // serde_json without arbitrary precision: every other number is an f64.
                n.as_f64().unwrap_or(f64::NAN).into_pyobject(py)?.into_any()
            }
        }
        Value::String(s) => PyString::new(py, s).into_any(),
        Value::Array(a) => {
            let items = a
                .iter()
                .map(|x| to_py(py, x))
                .collect::<PyResult<Vec<_>>>()?;
            PyList::new(py, items)?.into_any()
        }
        Value::Object(m) => {
            let d = PyDict::new(py);
            for (k, x) in m {
                d.set_item(k, to_py(py, x)?)?;
            }
            d.into_any()
        }
    })
}

/// All Jouleon tools, in the order of `jouleon_ai::tools::specs()`.
///
/// Returns a list of dicts with keys `name` (str), `description` (str, states the units) and
/// `input_schema` (dict, JSON Schema of the arguments).
#[pyfunction]
fn tools(py: Python<'_>) -> PyResult<Bound<'_, PyList>> {
    let items = jouleon_ai::tools::specs()
        .into_iter()
        .map(|s| {
            let d = PyDict::new(py);
            d.set_item("name", s.name)?;
            d.set_item("description", s.description)?;
            d.set_item("input_schema", to_py(py, &s.input_schema)?)?;
            Ok(d)
        })
        .collect::<PyResult<Vec<_>>>()?;
    PyList::new(py, items)
}

/// Runs the tool `name` with the arguments `args` (a dict, or `None` for no arguments) through
/// `jouleon_ai::tools::call` and returns its JSON result as Python objects.
///
/// Raises `ToolError` (a `ValueError`) with the tool's message when the tool fails, including
/// for an unknown tool name; `TypeError`/`ValueError` when `args` cannot be converted to JSON.
#[pyfunction]
#[pyo3(signature = (name, args=None))]
fn call<'py>(
    py: Python<'py>,
    name: &str,
    args: Option<&Bound<'py, PyAny>>,
) -> PyResult<Bound<'py, PyAny>> {
    let args = match args {
        None => Value::Object(Map::new()),
        Some(a) if a.is_none() => Value::Object(Map::new()),
        Some(a) => {
            if !a.is_instance_of::<PyDict>() {
                return Err(PyTypeError::new_err(format!(
                    "tool arguments must be a dict, got {}",
                    type_name(a)
                )));
            }
            to_json(a, 0)?
        }
    };
    // FEM tools can run for a while: let other Python threads continue meanwhile.
    let result = py.detach(|| jouleon_ai::tools::call(name, &args));
    match result {
        Ok(v) => to_py(py, &v),
        Err(msg) => Err(ToolError::new_err(msg)),
    }
}

#[pymodule]
fn _jouleon(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add("__version__", env!("CARGO_PKG_VERSION"))?;
    m.add("ToolError", m.py().get_type::<ToolError>())?;
    m.add_function(wrap_pyfunction!(tools, m)?)?;
    m.add_function(wrap_pyfunction!(call, m)?)?;
    Ok(())
}
