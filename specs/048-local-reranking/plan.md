# Deployment plan

Use a standalone Compose stack with a two-CPU budget and a named model cache. Download and verify the pinned SafeTensors weights in a one-shot container. Run the API offline on the shared internal AI network and stage its Infisical-managed key in a private restart cache. Register the deployment through LiteLLM's model API after verifying a Restic recovery point. Verify the score ordering, explicit zero pricing, network exposure, and existing gateway routes. Roll back by removing the new LiteLLM deployment and stopping Infinity.
