resource "helm_release" "trident-protect-cluster1" {
  provider         = helm.cluster1
  name             = "trident-protect"
  namespace        = "trident-protect"
  create_namespace = true
  description      = null
  chart            = "trident-protect"
  version          = "100.2506.0"
  repository       = "https://netapp.github.io/trident-protect-helm-chart"
  set = [{
    name  = "clusterName"
    value = module.eks.cluster_name
  }]
  
  depends_on = [helm_release.trident]
}

resource "helm_release" "trident-protect-cluster2" {
  provider         = helm.cluster2
  name             = "trident-protect"
  namespace        = "trident-protect"
  create_namespace = true
  description      = null
  chart            = "trident-protect"
  version          = "100.2506.0"
  repository       = "https://netapp.github.io/trident-protect-helm-chart"
  
  set = [{
    name  = "clusterName"
    value = module.eks2.cluster_name
  }]

  depends_on = [helm_release.trident2]
}

resource "aws_s3_bucket" "trident_protect_bucket" {
  bucket = "eks-genai-protect-workshop"
  force_destroy = true
}

resource "aws_s3_bucket" "trident_protect_bucket_cluster2" {
  bucket = "eks-genai-protect-workshop-dest"
  force_destroy = true
}

resource "kubectl_manifest" "trident_protect_appvault_cluster1" {
  provider   = kubectl.cluster1
  depends_on = [helm_release.trident-protect-cluster1, aws_s3_bucket.trident_protect_bucket]
  yaml_body  = file("${path.module}/../manifests/protect/protect-vault.yaml")
}

resource "kubectl_manifest" "trident_protect_appvault_cluster2" {
  provider   = kubectl.cluster2
  depends_on = [helm_release.trident-protect-cluster2, aws_s3_bucket.trident_protect_bucket]
  yaml_body  = file("${path.module}/../manifests/protect/protect-vault.yaml")
}

resource "kubectl_manifest" "trident_protect_appvault_cluster2_dest" {
  provider   = kubectl.cluster2
  depends_on = [helm_release.trident-protect-cluster2, aws_s3_bucket.trident_protect_bucket_cluster2]
  yaml_body  = file("${path.module}/../manifests/protect/protect-vault-dest.yaml")
}

resource "kubectl_manifest" "trident_protect_application_cluster1" {
  provider   = kubectl.cluster1
  depends_on = [kubectl_manifest.trident_protect_appvault_cluster1]
  yaml_body  = file("${path.module}/../manifests/protect/protect-application.yaml")
}