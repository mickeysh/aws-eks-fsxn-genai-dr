resource "helm_release" "opensearch" {
  provider         = helm.cluster1
  name             = "opensearch-operator"
  namespace        = "genai"
  create_namespace = true
  description      = null
  chart            = "opensearch-operator"
  version          = "2.8.0"
  repository       = "https://opensearch-project.github.io/opensearch-k8s-operator/"

  depends_on = [module.eks]
}