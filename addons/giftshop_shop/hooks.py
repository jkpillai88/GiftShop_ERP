def post_init_hook(env):
    """Turn on the sales line discount column for internal users."""
    discount_group = env.ref('sale.group_discount_per_so_line')
    env.ref('base.group_user')._apply_group(discount_group)
