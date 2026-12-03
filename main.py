"""Command-line entry point for the car value retention project."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from src.collection import ListingImportError, import_authorized_sources
from src.preprocessing import (
    MSRPImportError,
    clean_listings,
    deduplicate_listings,
    import_msrp,
    join_msrp,
    write_clean_csv,
)
from src.features import (
    FeatureInputError,
    generate_features,
    read_integrated_csv,
    write_feature_csv,
)
from src.models import (
    ModelTrainingError,
    read_feature_csv,
    train_baseline_models,
    write_metrics_csv,
)
from src.visualization import VisualizationError, generate_visualizations, read_feature_rows


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate authorized CSV exports for pipeline step 1."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate_parser = subparsers.add_parser(
        "validate",
        help="Validate one or more authorized source exports.",
    )
    validate_parser.add_argument(
        "--input",
        action="append",
        required=True,
        type=Path,
        help="Authorized CSV export; repeat --input for multiple sources.",
    )
    validate_parser.add_argument(
        "--source",
        action="append",
        default=[],
        metavar="FILE=NAME",
        help="Optional source override for an export, as FILE=NAME.",
    )

    clean_parser = subparsers.add_parser(
        "clean",
        help="Import, validate, normalize, and clean authorized source exports.",
    )
    clean_parser.add_argument(
        "--input",
        action="append",
        required=True,
        type=Path,
        help="Authorized CSV export; repeat --input for multiple sources.",
    )
    clean_parser.add_argument(
        "--source",
        action="append",
        default=[],
        metavar="FILE=NAME",
        help="Optional source override for an export, as FILE=NAME.",
    )
    clean_parser.add_argument(
        "--output",
        required=True,
        type=Path,
        help="Destination for the cleaned CSV.",
    )

    deduplicate_parser = subparsers.add_parser(
        "deduplicate",
        help="Clean and deduplicate authorized source exports.",
    )
    deduplicate_parser.add_argument(
        "--input",
        action="append",
        required=True,
        type=Path,
        help="Authorized CSV export; repeat --input for multiple sources.",
    )
    deduplicate_parser.add_argument(
        "--source",
        action="append",
        default=[],
        metavar="FILE=NAME",
        help="Optional source override for an export, as FILE=NAME.",
    )
    deduplicate_parser.add_argument(
        "--output",
        required=True,
        type=Path,
        help="Destination for the deduplicated CSV.",
    )

    prepare_parser = subparsers.add_parser(
        "prepare",
        help="Clean, deduplicate, and join authorized listings to historical MSRP.",
    )
    prepare_parser.add_argument(
        "--input",
        action="append",
        required=True,
        type=Path,
        help="Authorized CSV listing export; repeat --input for multiple sources.",
    )
    prepare_parser.add_argument(
        "--source",
        action="append",
        default=[],
        metavar="FILE=NAME",
        help="Optional source override for an export, as FILE=NAME.",
    )
    prepare_parser.add_argument(
        "--msrp",
        required=True,
        type=Path,
        help="Historical MSRP lookup CSV.",
    )
    prepare_parser.add_argument(
        "--output",
        required=True,
        type=Path,
        help="Destination for the integrated CSV.",
    )

    features_parser = subparsers.add_parser(
        "features",
        help="Generate description and numeric features for integrated listings.",
    )
    features_parser.add_argument(
        "--input",
        required=True,
        type=Path,
        help="Integrated listing CSV.",
    )
    features_parser.add_argument(
        "--output",
        required=True,
        type=Path,
        help="Destination for the featured CSV.",
    )
    features_parser.add_argument(
        "--reference-year",
        type=int,
        default=datetime.now().year,
        help="Year used to calculate vehicle age.",
    )

    train_parser = subparsers.add_parser(
        "train",
        help="Train and compare baseline retention regressors.",
    )
    train_parser.add_argument(
        "--input",
        required=True,
        type=Path,
        help="Featured or integrated CSV containing retention_ratio.",
    )
    train_parser.add_argument(
        "--output",
        required=True,
        type=Path,
        help="Destination for model comparison metrics CSV.",
    )

    visualize_parser = subparsers.add_parser(
        "visualize",
        help="Analyze baseline models and create evaluation charts.",
    )
    visualize_parser.add_argument(
        "--input",
        required=True,
        type=Path,
        help="Featured or integrated CSV containing retention_ratio.",
    )
    visualize_parser.add_argument(
        "--output-dir",
        required=True,
        type=Path,
        help="Directory for generated PNG charts.",
    )

    return parser


def parse_source_overrides(values: list[str]) -> dict[str, str]:
    overrides: dict[str, str] = {}
    for value in values:
        if "=" not in value:
            raise ListingImportError("--source must use the FILE=NAME format")
        file_name, source_name = value.split("=", 1)
        if not file_name.strip() or not source_name.strip():
            raise ListingImportError("--source must use the FILE=NAME format")
        overrides[str(Path(file_name.strip()).resolve())] = source_name.strip()
    return overrides


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "validate":
            override_names = parse_source_overrides(args.source)
            listings, manifest = import_authorized_sources(
                args.input,
                source_names=override_names,
            )
            print(
                json.dumps(
                    {
                        "valid": True,
                        "total_row_count": len(listings),
                        "manifest": manifest.to_dict(),
                    },
                    indent=2,
                )
            )
            return 0
        if args.command == "clean":
            override_names = parse_source_overrides(args.source)
            listings, manifest = import_authorized_sources(
                args.input,
                source_names=override_names,
            )
            cleaned, report = clean_listings(listings)
            output_path = write_clean_csv(args.output, cleaned)
            print(
                json.dumps(
                    {
                        "valid": True,
                        "output": str(output_path),
                        "manifest": manifest.to_dict(),
                        "cleaning_report": report.to_dict(),
                    },
                    indent=2,
                )
            )
            return 0
        if args.command == "deduplicate":
            override_names = parse_source_overrides(args.source)
            listings, manifest = import_authorized_sources(
                args.input,
                source_names=override_names,
            )
            cleaned, cleaning_report = clean_listings(listings)
            deduplicated, deduplication_report = deduplicate_listings(cleaned)
            output_path = write_clean_csv(args.output, deduplicated)
            print(
                json.dumps(
                    {
                        "valid": True,
                        "output": str(output_path),
                        "manifest": manifest.to_dict(),
                        "cleaning_report": cleaning_report.to_dict(),
                        "deduplication_report": deduplication_report.to_dict(),
                    },
                    indent=2,
                )
            )
            return 0
        if args.command == "prepare":
            override_names = parse_source_overrides(args.source)
            listings, manifest = import_authorized_sources(
                args.input,
                source_names=override_names,
            )
            cleaned, cleaning_report = clean_listings(listings)
            deduplicated, deduplication_report = deduplicate_listings(cleaned)
            msrp_rows = import_msrp(args.msrp)
            integrated, msrp_report = join_msrp(deduplicated, msrp_rows)
            output_path = write_clean_csv(args.output, integrated)
            print(
                json.dumps(
                    {
                    "valid": True,
                    "output": str(output_path),
                    "manifest": manifest.to_dict(),
                    "cleaning_report": cleaning_report.to_dict(),
                    "deduplication_report": deduplication_report.to_dict(),
                    "msrp_join_report": msrp_report.to_dict(),
                    },
                    indent=2,
                )
            )
            return 0
        if args.command == "features":
            listings = read_integrated_csv(args.input)
            featured, report = generate_features(
                listings,
                reference_year=args.reference_year,
            )
            output_path = write_feature_csv(args.output, featured)
            print(
                json.dumps(
                    {
                        "valid": True,
                        "output": str(output_path),
                        "feature_report": report.to_dict(),
                        "target_leakage_warning": (
                            "listing_price, retention_ratio, and "
                            "depreciation_percentage must not be predictor features"
                        ),
                    },
                    indent=2,
                )
            )
            return 0
        if args.command == "train":
            rows = read_feature_csv(args.input)
            metrics, report = train_baseline_models(rows)
            output_path = write_metrics_csv(args.output, metrics)
            print(
                json.dumps(
                    {
                        "valid": True,
                        "output": str(output_path),
                        "training_report": report.to_dict(),
                    },
                    indent=2,
                )
            )
            return 0
        if args.command == "visualize":
            rows = read_feature_rows(args.input)
            artifacts = generate_visualizations(rows, args.output_dir)
            print(json.dumps({"valid": True, "artifacts": artifacts}, indent=2))
            return 0
    except (
        ListingImportError,
        MSRPImportError,
        FeatureInputError,
        ModelTrainingError,
        VisualizationError,
    ) as error:
        print(json.dumps({"valid": False, "error": str(error)}), file=sys.stderr)
        return 2

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
