            // -- QuadWeave: see src/README.md --
            if (!BPar.UpdateSharp)
                RemPar.creaseAngle = 0;
            else if (BPar.sharp_feature_thr < RemPar.creaseAngle)
                RemPar.creaseAngle = BPar.sharp_feature_thr;
