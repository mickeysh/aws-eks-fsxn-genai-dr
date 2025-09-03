
resource "helm_release" "trident" {
  provider         = helm.cluster1
  name             = "trident-operator"
  namespace        = "trident"
  create_namespace = true
  description      = null
  chart            = "trident-operator"
  version          = "100.2506.0"
  repository       = "https://netapp.github.io/trident-helm-chart"
  values           = [file("${path.module}/values.yaml")]

  set = [{
    name  = "nodePrep"
    value = "{iscsi}"
  }
  ]

  depends_on = [module.eks]
}

resource "time_sleep" "wait_30_seconds" {
  depends_on = [helm_release.trident, helm_release.trident2]

  create_duration  = "30s"
  destroy_duration = "60s"
}

resource "kubectl_manifest" "trident_backend_config_nas" {
  provider   = kubectl.cluster1
  depends_on = [time_sleep.wait_30_seconds]
  yaml_body = templatefile("${path.module}/../manifests/backendnas.yaml.tpl",
    {
      fs_id      = aws_fsx_ontap_file_system.eksfs.id
      fs_svm     = aws_fsx_ontap_storage_virtual_machine.ekssvm.name
      secret_arn = aws_secretsmanager_secret.fsxn_password_secret.arn
    }
  )
}

resource "kubectl_manifest" "trident_backend_config_san" {
  provider   = kubectl.cluster1
  depends_on = [time_sleep.wait_30_seconds]
  yaml_body = templatefile("${path.module}/../manifests/backendsan.yaml.tpl",
    {
      fs_id      = aws_fsx_ontap_file_system.eksfs.id
      fs_svm     = aws_fsx_ontap_storage_virtual_machine.ekssvm.name
      secret_arn = aws_secretsmanager_secret.fsxn_password_secret.arn
    }
  )
}

resource "kubectl_manifest" "trident_storage_class_nas" {
  provider   = kubectl.cluster1
  depends_on = [kubectl_manifest.trident_backend_config_nas]
  yaml_body  = file("${path.module}/../manifests/storageclass.yaml")
}

resource "kubectl_manifest" "trident_storage_class_san" {
  provider   = kubectl.cluster1
  depends_on = [kubectl_manifest.trident_backend_config_san]
  yaml_body  = file("${path.module}/../manifests/storageclasssan.yaml")
}

resource "kubectl_manifest" "trident_volume_snapshot_class_cluster1" {
  provider   = kubectl.cluster1
  depends_on = [helm_release.trident]
  yaml_body  = file("${path.module}/../manifests/fsxn-volume-snapshot-class.yaml")
}

resource "helm_release" "trident2" {
  provider         = helm.cluster2
  name             = "trident-operator"
  namespace        = "trident"
  create_namespace = true
  description      = null
  chart            = "trident-operator"
  version          = "100.2506.0"
  repository       = "https://netapp.github.io/trident-helm-chart"
  values           = [file("${path.module}/values.yaml")]

  set = [{
    name  = "nodePrep"
    value = "{iscsi}"
  }
  ]

  depends_on = [module.eks2]
}

resource "kubectl_manifest" "trident_backend_config2_nas" {
  provider   = kubectl.cluster2
  depends_on = [time_sleep.wait_30_seconds]
  yaml_body = templatefile("${path.module}/../manifests/backendnas.yaml.tpl",
    {
      fs_id      = aws_fsx_ontap_file_system.eksfs2.id
      fs_svm     = aws_fsx_ontap_storage_virtual_machine.ekssvm2.name
      secret_arn = aws_secretsmanager_secret.fsxn_password_secret.arn
    }
  )
}

resource "kubectl_manifest" "trident_backend_config2_san" {
  provider   = kubectl.cluster2
  depends_on = [time_sleep.wait_30_seconds]
  yaml_body = templatefile("${path.module}/../manifests/backendsan.yaml.tpl",
    {
      fs_id      = aws_fsx_ontap_file_system.eksfs2.id
      fs_svm     = aws_fsx_ontap_storage_virtual_machine.ekssvm2.name
      secret_arn = aws_secretsmanager_secret.fsxn_password_secret.arn
    }
  )
}

resource "kubectl_manifest" "trident_storage_class2_nas" {
  provider   = kubectl.cluster2
  depends_on = [kubectl_manifest.trident_backend_config2_nas]
  yaml_body  = file("${path.module}/../manifests/storageclass.yaml")
}

resource "kubectl_manifest" "trident_storage_class2_san" {
  provider   = kubectl.cluster2
  depends_on = [kubectl_manifest.trident_backend_config2_san]
  yaml_body  = file("${path.module}/../manifests/storageclasssan.yaml")
}

resource "kubectl_manifest" "trident_volume_snapshot_class_cluster2" {
  provider   = kubectl.cluster2
  depends_on = [helm_release.trident2]
  yaml_body  = file("${path.module}/../manifests/fsxn-volume-snapshot-class.yaml")
}

resource "kubernetes_namespace_v1" "cluster1_genai" {
  provider = kubernetes.cluster1
  metadata {
    name = "genai"
  }

  depends_on = [module.eks]
}

resource "kubernetes_namespace_v1" "cluster2_genai" {
  provider = kubernetes.cluster2
  metadata {
    name = "genai"
  }

  depends_on = [module.eks2]
}

data "http" "ip" {
  url = "https://api.ipify.org"
}

resource "kubectl_manifest" "peer_delete" {
  provider           = kubectl.cluster1
  override_namespace = "trident"
  wait               = true
  depends_on         = [kubernetes_namespace_v1.cluster1_genai]
  yaml_body = templatefile("${path.module}/../manifests/peercm.yaml.tpl",
    {
      fs_id       = aws_fsx_ontap_file_system.eksfs.id
      svm_name    = aws_fsx_ontap_storage_virtual_machine.ekssvm.name
      fs_dr_id    = aws_fsx_ontap_file_system.eksfs2.id
      svm_dr_name = aws_fsx_ontap_storage_virtual_machine.ekssvm2.name
      secret_id   = aws_secretsmanager_secret.fsxn_password_secret.id
      region      = data.aws_region.current.region
      peer_create = "false"
      peer_name   = "peer-delete"
    }
  )
}

resource "kubectl_manifest" "peer_create" {
  provider           = kubectl.cluster1
  override_namespace = "trident"
  wait               = true
  depends_on         = [kubernetes_namespace_v1.cluster1_genai]
  yaml_body = templatefile("${path.module}/../manifests/peercm.yaml.tpl",
    {
      fs_id       = aws_fsx_ontap_file_system.eksfs.id
      svm_name    = aws_fsx_ontap_storage_virtual_machine.ekssvm.name
      fs_dr_id    = aws_fsx_ontap_file_system.eksfs2.id
      svm_dr_name = aws_fsx_ontap_storage_virtual_machine.ekssvm2.name
      secret_id   = aws_secretsmanager_secret.fsxn_password_secret.id
      region      = data.aws_region.current.region
      peer_create = "true"
      peer_name   = "peer-create"
    }
  )
}