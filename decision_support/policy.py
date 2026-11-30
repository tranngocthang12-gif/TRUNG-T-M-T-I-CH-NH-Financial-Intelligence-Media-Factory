"""One fail-closed policy for the new research lane; no mechanism to grant live rights."""
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

import yaml

ROOT = Path(__file__).resolve().parents[1]
CAPABILITIES = frozenset({"analysis", "book_application", "conditional_decisions",
                          "legacy_research", "live_orders", "autonomous_spending",
                          "public_recommendations"})
UNIMPLEMENTED = frozenset({"live_orders", "autonomous_spending", "public_recommendations"})


class PolicyError(ValueError):
    pass


class _UniquePolicyLoader(yaml.SafeLoader):
    """Reject ambiguous duplicate keys, including YAML merge overrides."""


def _unique_mapping(loader, node):
    loader.flatten_mapping(node)
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node)
        try:
            if key in result:
                raise PolicyError("Duplicate policy key")
            result[key] = loader.construct_object(value_node)
        except TypeError as exc:
            raise PolicyError("Unhashable policy key") from exc
    return result


_UniquePolicyLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _unique_mapping)


@dataclass(frozen=True)
class Policy:
    version: int
    mode: str
    capabilities: Mapping[str, bool]

    def __post_init__(self):
        caps = self.capabilities
        if type(self.version) is not int or self.version != 1 or self.mode != "paper":
            raise PolicyError("Only policy v1 in paper mode is implemented")
        if not isinstance(caps, Mapping) or set(caps) != CAPABILITIES or any(type(v) is not bool for v in caps.values()):
            raise PolicyError("Explicit boolean capabilities are required")
        if any(caps[c] for c in UNIMPLEMENTED):
            raise PolicyError("Live orders, spending and public recommendations are not implemented")
        if (caps["conditional_decisions"] or caps["book_application"]) and not caps["analysis"]:
            raise PolicyError("Conditional decisions and book application require analysis capability")
        object.__setattr__(self, "capabilities", MappingProxyType(dict(caps)))

    def require(self, capability: str) -> None:
        if capability not in CAPABILITIES:
            raise PolicyError(f"Unknown capability: {capability}")
        if capability in UNIMPLEMENTED or self.capabilities.get(capability) is not True:
            raise PolicyError(f"Capability is not enabled: {capability}")


def load_policy(root: Path = ROOT) -> Policy:
    try:
        obj = yaml.load((Path(root) / "governance/DECISION_POLICY.yaml").read_text(encoding="utf-8"),
                        Loader=_UniquePolicyLoader)
    except (OSError, UnicodeError, yaml.YAMLError, RecursionError) as exc:
        raise PolicyError("Missing or unreadable DECISION_POLICY.yaml") from exc
    if not isinstance(obj, dict) or set(obj) != {"version", "mode", "capabilities"}:
        raise PolicyError("Policy must contain version, mode, capabilities only")
    if type(obj["version"]) is not int or obj["version"] != 1 or obj["mode"] != "paper":
        raise PolicyError("This implementation supports policy v1, paper mode only")
    caps = obj["capabilities"]
    if not isinstance(caps, dict) or set(caps) != CAPABILITIES or any(type(v) is not bool for v in caps.values()):
        raise PolicyError("Every capability must be an explicit boolean; unknown capabilities are rejected")
    if any(caps[c] for c in UNIMPLEMENTED):
        raise PolicyError("Live orders, spending and public recommendations are not implemented")
    return Policy(1, "paper", dict(caps))


def require_legacy_research(root: Path, requested_trials: int) -> None:
    """Positive trials require explicit permission from code root AND data root.

    TTC_HOME is not a source of authority. No config fallback. Isolated tests
    may patch ROOT in their own test process and supply an explicit test policy.
    """
    if type(requested_trials) is not int or requested_trials < 0:
        raise PolicyError("requested_trials must be a nonnegative integer")
    if requested_trials == 0:
        return
    code_root = Path(ROOT).resolve()
    data_root = Path(root).resolve()
    load_policy(code_root).require("legacy_research")
    if data_root != code_root:
        load_policy(data_root).require("legacy_research")
