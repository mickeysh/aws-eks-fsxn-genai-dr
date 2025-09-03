module "eks2" {
  source          = "terraform-aws-modules/eks/aws"
  version         = "21.1.5"
  
  name               = local.cluster2_name
  kubernetes_version = var.kubernetes_version
  subnet_ids         = module.vpc2.private_subnets

  enable_irsa             = true
  endpoint_public_access  = true

  authentication_mode                      = "API"
  enable_cluster_creator_admin_permissions = true

  vpc_id = module.vpc2.vpc_id

  eks_managed_node_groups = {

    eks-genai-node-group = {
      ami_type               = "AL2023_x86_64_STANDARD"
      instance_types         = ["t3.xlarge"]
      vpc_security_group_ids = [aws_security_group.all_worker_mgmt_2.id]
      min_size     = 2
      max_size     = 6
      desired_size = 2
      metadata_options = {
        http_tokens = "required"
        http_put_response_hop_limit = 2
      }
    }
  }

  addons = {
    coredns                = {}
    snapshot-controller    = {}
    eks-pod-identity-agent = {
      before_compute = true
    }
    kube-proxy             = {}
    vpc-cni                = {
      before_compute = true
    }
  }

}