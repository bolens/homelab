<?php
// Keep publisher preference, but try each available strategy at most once.
$path = '/var/www/html/app/Services/FetchManager.php';
$before = file_get_contents($path);
$start = strpos($before, '        // Use domain-specific fetchStrategies');
$end = strpos($before, '        $lastError = null;', $start);
if ($start === false || $end === false || substr_count($before, 'return $strategies[$strategyName]->fetch($url, $rules);') !== 1) {
    throw new RuntimeException('Unexpected upstream preferred-strategy implementation');
}
$replacement = <<<'CODE'
        $strategyName = $rules['fetchStrategies'] ?? null;
        $preferred = is_string($strategyName) && isset($strategies[$strategyName]) ? [$strategyName] : [];
        $cascade = array_filter(
            array_unique(array_merge($preferred, ['fetchContent', 'fetchFromWaybackMachine', 'fetchFromSelenium'])),
            fn (string $name): bool => $this->strategyAvailable($name),
        );
CODE;
$after = substr_replace($before, $replacement . "\n", $start, $end - $start);
$needle = '        throw $lastError ?? new MarretaException(MarretaError::ContentError);';
if (substr_count($after, $needle) !== 1) {
    throw new RuntimeException('Unexpected upstream exhausted-strategy implementation');
}
$after = str_replace($needle, <<<'CODE'
        throw new MarretaException(
            $lastError?->error() ?? MarretaError::ContentError,
            'All configured retrieval strategies failed. The publisher may block requests, require a subscription, or have no usable archive.',
            $lastError,
        );
CODE, $after);
if (file_put_contents($path, $after) !== strlen($after)) {
    throw new RuntimeException('Could not write strategy fallback patch');
}
// The browser error page uses the translated message, while API clients get details.
$path = '/var/www/html/lang/en/marreta.php';
$before = file_get_contents($path);
$old = 'The server returned an error while trying to access the page. Please try again later.';
$new = 'The page could not be retrieved. The publisher may block automated requests or require a subscription. A usable archive may also be unavailable.';
if (substr_count($before, $old) !== 1) {
    throw new RuntimeException('Unexpected upstream English HTTP error message');
}
file_put_contents($path, str_replace($old, $new, $before));
