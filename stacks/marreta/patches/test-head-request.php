<?php
// Exercise original and patched application methods against real bundled Guzzle.
require '/var/www/html/vendor/autoload.php';
require '/tmp/marreta-patch/FetchManager.before.php';
Illuminate\Support\Facades\Http::swap(new Illuminate\Http\Client\Factory());
$directory = sys_get_temp_dir() . '/marreta-head-' . bin2hex(random_bytes(8));
mkdir($directory, 0700);
file_put_contents($directory . '/index.php', '<?php echo "controlled-head-target";');
$process = proc_open([PHP_BINARY, '-S', '127.0.0.1:18991', '-t', $directory],
    [['pipe', 'r'], ['file', '/dev/null', 'a'], ['file', '/dev/null', 'a']], $pipes);
if (!is_resource($process)) {
    throw new RuntimeException('Local HTTP fixture failed to start');
}
try {
    $ready = false;
    for ($attempt = 0; $attempt < 50; $attempt++) {
        $socket = @fsockopen('127.0.0.1', 18991, $errno, $error, 0.1);
        if ($socket !== false) {
            fclose($socket);
            $ready = true;
            break;
        }
        usleep(100000);
    }
    if (!$ready) {
        throw new RuntimeException('Local HTTP fixture was not ready');
    }
    $old = (new ReflectionClass(App\Services\FetchManagerBefore::class))->newInstanceWithoutConstructor();
    $fixed = (new ReflectionClass(App\Services\FetchManager::class))->newInstanceWithoutConstructor();
    $url = 'http://127.0.0.1:18991/';
    if ($old->checkStatus($url)['http_code'] !== 0) {
        throw new RuntimeException('Original Guzzle incompatibility was not reproduced');
    }
    if ($fixed->checkStatus($url)['http_code'] !== 200) {
        throw new RuntimeException('Patched native HEAD request failed');
    }
    echo "Original failure reproduced; patched native HEAD request passes.\n";
} finally {
    fclose($pipes[0]);
    proc_terminate($process);
    proc_close($process);
    unlink($directory . '/index.php');
    rmdir($directory);
}
