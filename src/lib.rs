//! Python bindings: `import jouleon`.

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

/// Losses and junction temperatures of a synchronous buck converter.
///
/// Returns a dict with conduction/switching losses in W and junction temperatures in °C.
#[pyfunction]
#[pyo3(signature = (v_in, v_out, i_out, f_sw, part="example-si-100v", i_ripple=0.0, t_ambient=25.0, r_th_ca=2.0))]
#[allow(clippy::too_many_arguments)]
fn buck_losses(
    py: Python<'_>,
    v_in: f64,
    v_out: f64,
    i_out: f64,
    f_sw: f64,
    part: &str,
    i_ripple: f64,
    t_ambient: f64,
    r_th_ca: f64,
) -> PyResult<Py<PyAny>> {
    let s = jouleon_library::find(part)
        .ok_or_else(|| PyValueError::new_err(format!("unknown component: {part}")))?;
    let op = jouleon_core::topology::BuckOperatingPoint {
        v_in,
        v_out,
        i_out,
        i_ripple,
        f_sw,
    };
    let r_th = s.z_th_jc.r_th() + r_th_ca;
    let r = op
        .losses_coupled(&s.electrical, &s.electrical, (r_th, r_th), t_ambient)
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    let d = pyo3::types::PyDict::new(py);
    d.set_item("high_side_conduction_w", r.losses.high_side.conduction)?;
    d.set_item("high_side_switching_w", r.losses.high_side.switching)?;
    d.set_item("low_side_conduction_w", r.losses.low_side.conduction)?;
    d.set_item("high_side_t_j", r.t_j_high_side)?;
    d.set_item("low_side_t_j", r.t_j_low_side)?;
    d.set_item("total_w", r.losses.total())?;
    Ok(d.into_any().unbind())
}

/// Ids of the built-in components.
#[pyfunction]
fn components() -> Vec<String> {
    jouleon_library::builtin()
        .into_iter()
        .map(|s| s.id)
        .collect()
}

#[pymodule]
fn jouleon(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(buck_losses, m)?)?;
    m.add_function(wrap_pyfunction!(components, m)?)?;
    Ok(())
}
