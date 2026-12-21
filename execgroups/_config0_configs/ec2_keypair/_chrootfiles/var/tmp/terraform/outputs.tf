output "key_name" {
  description = "Caller-supplied name of the EC2 key pair."
  value       = aws_key_pair.generated.key_name
}

output "key_pair_id" {
  description = "Generated EC2 key pair ID."
  value       = aws_key_pair.generated.key_pair_id
}

output "fingerprint" {
  description = "Fingerprint EC2 reports for the imported RSA public key."
  value       = aws_key_pair.generated.fingerprint
}
