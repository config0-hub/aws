locals {
  # Sort caller tags by key before merging the product tag.
  sorted_cloud_tags = [
    for k in sort(keys(var.cloud_tags)) : {
      key   = k
      value = var.cloud_tags[k]
    }
  ]

  # The product argument wins if cloud_tags also contains Product.
  all_tags = merge(
    { for item in local.sorted_cloud_tags : item.key => item.value },
    {
      Product = var.product
    }
  )
}
