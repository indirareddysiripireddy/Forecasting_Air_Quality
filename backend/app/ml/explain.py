import numpy as np
import shap


def explain(pipeline, background, frame):
    estimator = pipeline.named_steps["regressor"]
    transformed = pipeline[:-1].transform(frame)
    columns = list(pipeline[:-1].get_feature_names_out())
    if type(estimator).__name__ == "LinearRegression":
        explainer = shap.LinearExplainer(estimator, background)
        explanation = explainer(transformed)
        method = "shap_linear"
    else:
        try:
            explainer = shap.TreeExplainer(
                estimator,
                data=background,
                feature_perturbation="interventional",
                model_output="raw",
            )
            explanation = explainer(transformed, check_additivity=True)
            method = "shap_tree_interventional"
        except (ValueError, TypeError, AttributeError, shap.utils._exceptions.InvalidModelError):
            # Actual SHAP permutation estimates, never invented importances.
            explainer = shap.Explainer(
                estimator.predict,
                shap.maskers.Independent(background[:32]),
                algorithm="permutation",
                seed=42,
            )
            explanation = explainer(transformed, max_evals=2 * transformed.shape[1] + 1)
            method = "shap_permutation"
    contributions = np.asarray(explanation.values, dtype=float)
    bases = np.asarray(explanation.base_values, dtype=float).reshape(-1)
    raw = np.asarray(estimator.predict(transformed), dtype=float).reshape(-1)
    if not np.isfinite(contributions).all() or not np.allclose(
        bases + contributions.sum(axis=1), raw, rtol=0.02, atol=0.1
    ):
        raise ValueError("SHAP additivity/finite check failed")
    return {
        "status": "available",
        "method": method,
        "feature_names": columns,
        "base_values": bases.tolist(),
        "contributions": contributions.tolist(),
        "raw_predictions": raw.tolist(),
        "limitations": [
            "Explains model output, not physical causation.",
            "SHAP values refer to the raw regression output before documented nonnegative clipping.",
            "Background is drawn only from the training partition.",
        ],
    }
