# resource "aws_vpc_endpoint" "guardduty1" {
#   vpc_id              = module.vpc.vpc_id
#   service_name        = "com.amazonaws.${var.aws_region}.guardduty-data"
#   vpc_endpoint_type   = "Interface"
#   subnet_ids          = [module.vpc.private_subnets[0], module.vpc.public_subnets[0]]

#   # Associate the VPC endpoint with the security group.
#   security_group_ids = [
#     aws_security_group.guardduty_endpoint_sg1.id,
#   ]
# }

# resource "aws_security_group" "guardduty_endpoint_sg1" {
#   name        = "guardduty_endpoint_sg1"
#   description = "Allow inbound HTTPS traffic for GuardDuty VPC endpoint"
#   vpc_id      = module.vpc.vpc_id

#   # Inbound rule allowing HTTPS traffic from the VPC's CIDR block.
#   # This allows your VPC resources to talk to the endpoint.
#   ingress {
#     from_port   = 443
#     to_port     = 443
#     protocol    = "tcp"
#     cidr_blocks = [module.vpc.vpc_cidr_block]
#     description = "Allow inbound HTTPS from within the VPC"
#   }

#   # Allow all outbound traffic.
#   egress {
#     from_port   = 0
#     to_port     = 0
#     protocol    = "-1"
#     cidr_blocks = ["0.0.0.0/0"]
#   }
# }

# resource "aws_vpc_endpoint" "guardduty2" {
#   vpc_id              = module.vpc2.vpc_id
#   service_name        = "com.amazonaws.${var.aws_region}.guardduty-data"
#   vpc_endpoint_type   = "Interface"
#   subnet_ids          = [module.vpc2.private_subnets[0], module.vpc2.public_subnets[0]]

#   # Associate the VPC endpoint with the security group.
#   security_group_ids = [
#     aws_security_group.guardduty_endpoint_sg2.id,
#   ]
# }

# resource "aws_security_group" "guardduty_endpoint_sg2" {
#   name        = "guardduty_endpoint_sg2"
#   description = "Allow inbound HTTPS traffic for GuardDuty VPC endpoint"
#   vpc_id      = module.vpc2.vpc_id

#   # Inbound rule allowing HTTPS traffic from the VPC's CIDR block.
#   # This allows your VPC resources to talk to the endpoint.
#   ingress {
#     from_port   = 443
#     to_port     = 443
#     protocol    = "tcp"
#     cidr_blocks = [module.vpc2.vpc_cidr_block]
#     description = "Allow inbound HTTPS from within the VPC"
#   }

#   # Allow all outbound traffic.
#   egress {
#     from_port   = 0
#     to_port     = 0
#     protocol    = "-1"
#     cidr_blocks = ["0.0.0.0/0"]
#   }
# }