        // -- QuadWeave: see src/README.md --
        if (const char *value = std::getenv("QUADWEAVE_FIELD_CURVATURE")) {
            const double weight = std::atof(value);
            if (weight >= 0.0 && weight <= 1.0)
                FieldParam.alpha_curv = weight;
        }
        if (const char *value = std::getenv("QUADWEAVE_FIELD_RING")) {
            const int ring = std::atoi(value);
            if (ring >= 1 && ring <= 12)
                FieldParam.curvRing = ring;
        }
