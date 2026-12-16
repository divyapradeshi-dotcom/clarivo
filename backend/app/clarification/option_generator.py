from __future__ import annotations

import re

from app.clarification.semantic_layer import SchemaInventory
from app.schemas.clarification_models import (
    AmbiguityCategory,
    BusinessDefinitionsConfig,
    ClarificationQuestion,
    LLMSemanticAssessment,
    SemanticContext,
)

_DOTTED_REF_RE = re.compile(r"\b([a-z_][a-z0-9_]*)\.([a-z_][a-z0-9_]*)\b")


class OptionGenerator:
    """Generates and validates schema-grounded clarification questions and options."""

    def generate(
        self,
        *,
        semantic_context: SemanticContext,
        inventory: SchemaInventory,
        llm_assessment: LLMSemanticAssessment,
        business_config: BusinessDefinitionsConfig | None = None,
    ) -> list[ClarificationQuestion]:
        """Return up to 2 grounded ClarificationQuestion objects."""
        if not llm_assessment.is_supported or semantic_context.unsupported_reasons:
            return []

        config = business_config or BusinessDefinitionsConfig()
        grounded: list[ClarificationQuestion] = []
        seen_ids: set[str] = set()

        for candidate in llm_assessment.candidate_questions:
            if candidate.id in seen_ids:
                continue
            valid_options = self._ground_options(candidate.options, inventory)
            if not valid_options:
                valid_options = self._fallback_options_for_category(candidate.category, inventory)
            if not valid_options and not candidate.allow_custom_input:
                continue

            default_val = self._resolve_explicit_default(candidate, config, valid_options)
            seen_ids.add(candidate.id)
            grounded.append(
                ClarificationQuestion(
                    id=candidate.id,
                    question=candidate.question,
                    options=valid_options,
                    default=default_val,
                    allow_custom_input=candidate.allow_custom_input,
                    category=candidate.category,
                )
            )
            if len(grounded) >= 2:
                break

        # If deterministic semantic layer flagged missing elements and LLM returned none,
        # synthesize grounded questions from the actual schema inventory.
        if not grounded:
            combined_missing = list(
                dict.fromkeys([*semantic_context.missing_elements, *llm_assessment.missing_elements])
            )
            for category in combined_missing:
                synth = self._synthesize_question(category, inventory, config)
                if synth is not None and synth.id not in seen_ids:
                    seen_ids.add(synth.id)
                    grounded.append(synth)
                if len(grounded) >= 2:
                    break

        return grounded

    def _ground_options(self, options: list[str], inventory: SchemaInventory) -> list[str]:
        """Keep options that do not reference non-existent table.column pairs."""
        valid: list[str] = []
        seen: set[str] = set()
        for opt in options:
            cleaned = opt.strip()
            if not cleaned or cleaned in seen:
                continue
            # Check any explicit table.column references against actual schema
            refs = _DOTTED_REF_RE.findall(cleaned.lower())
            all_refs_exist = True
            for tname, cname in refs:
                if tname not in inventory.columns_by_table or cname not in inventory.columns_by_table[tname]:
                    all_refs_exist = False
                    break
            if all_refs_exist:
                seen.add(cleaned)
                valid.append(cleaned)
        return valid

    def _resolve_explicit_default(
        self,
        question: ClarificationQuestion,
        config: BusinessDefinitionsConfig,
        valid_options: list[str],
    ) -> str | None:
        """Only allow a default option when backed by an explicit business rule."""
        if question.category == "missing_time_period" and config.default_time_rule:
            if config.default_time_rule in valid_options:
                return config.default_time_rule
        if question.default and question.default in valid_options:
            for bdef in config.definitions.values():
                if bdef.term.lower() in question.question.lower() or (
                    bdef.default_time_period and bdef.default_time_period == question.default
                ):
                    return question.default
        return None

    def _fallback_options_for_category(
        self,
        category: AmbiguityCategory | None,
        inventory: SchemaInventory,
    ) -> list[str]:
        if category in ("missing_metric", "multiple_columns", "unclear_ranking"):
            opts = [f"Sum of {col}" for col in inventory.monetary_columns[:3]]
            if inventory.quantity_columns:
                opts.append(f"Total {inventory.quantity_columns[0]}")
            if inventory.tables_by_name:
                primary_table = next(iter(inventory.tables_by_name.keys()))
                opts.append(f"Row count from {primary_table}")
            return list(dict.fromkeys(opts))[:4]

        if category == "missing_grouping":
            opts = ["Overall total"]
            if inventory.date_columns:
                opts.append(f"Monthly (by {inventory.date_columns[0]})")
            for cat_col in inventory.categorical_columns[:2]:
                opts.append(f"By {cat_col}")
            return list(dict.fromkeys(opts))[:4]

        if category == "missing_time_period" and inventory.date_columns:
            return [
                "Last 30 days",
                "Last 90 days",
                "Year to date",
                "All available time",
            ]

        return []

    def _synthesize_question(
        self,
        category: AmbiguityCategory,
        inventory: SchemaInventory,
        config: BusinessDefinitionsConfig,
    ) -> ClarificationQuestion | None:
        options = self._fallback_options_for_category(category, inventory)
        if not options:
            return None

        if category in ("missing_metric", "multiple_columns", "unclear_ranking"):
            return ClarificationQuestion(
                id="metric",
                question="Which metric would you like to use?",
                options=options,
                default=None,
                allow_custom_input=True,
                category=category,
            )
        if category == "missing_grouping":
            return ClarificationQuestion(
                id="grouping",
                question="How would you like the results grouped?",
                options=options,
                default=None,
                allow_custom_input=True,
                category=category,
            )
        if category == "missing_time_period":
            default_val = (
                config.default_time_rule
                if config.default_time_rule in options
                else None
            )
            return ClarificationQuestion(
                id="time_period",
                question="Which time period should be included?",
                options=options,
                default=default_val,
                allow_custom_input=True,
                category=category,
            )
        return None
