<?php
// Guzzle manages CURLOPT_NOBODY from the HTTP method. Reject upstream drift.
$path = '/var/www/html/app/Services/FetchManager.php';
$before = file_get_contents($path);
$needle = "            'curl' => [\n                CURLOPT_NOBODY => true,\n            ],\n";
if (substr_count($before, $needle) !== 1) {
    throw new RuntimeException('Expected exactly one incompatible HEAD option');
}
file_put_contents('/tmp/marreta-patch/FetchManager.before.php', str_replace(
    'final class FetchManager', 'final class FetchManagerBefore', $before
));
$after = str_replace($needle, '', $before);
if (file_put_contents($path, $after) !== strlen($after)) {
    throw new RuntimeException('Could not write patched FetchManager');
}
