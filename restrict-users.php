
<?php
/**
 * Plugin Name: Restrict Public User REST API
 * Description: Blocks unauthenticated user enumeration via REST.
 */

add_filter('rest_pre_dispatch', function ($result, $server, $request) {
    $route = $request->get_route();

    if (
        !is_user_logged_in() &&
        preg_match('#^/wp/v2/users(?:/|$)#', $route)
    ) {
        return new WP_Error(
            'rest_forbidden',
            'Authentication is required.',
            array('status' => 401)
        );
    }

    return $result;
}, 10, 3);
