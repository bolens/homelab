<?php
// Load the actual patched manager with deterministic strategy doubles.
namespace App\Services\Fetch {
    final class Fixture {
        public static array $calls = [];
        public static array $results = [];
        public static function fetch(string $name): string {
            self::$calls[] = $name;
            $result = self::$results[$name] ?? '';
            if ($result instanceof \Throwable) { throw $result; }
            return $result;
        }
    }
    final class CurlFetchStrategy { public function fetch($url, $rules): string { return Fixture::fetch('curl'); } }
    final class WaybackFetchStrategy { public function fetch($url, $rules): string { return Fixture::fetch('wayback'); } }
    final class BrowserFetchStrategy { public function fetch($url, $rules): string { return Fixture::fetch('browser'); } }
}
namespace {
    function config($key) { return $GLOBALS['browserEnabled'] ? 'ws://fixture/' : null; }
    function trans($key, ...$args) { return $key; }
    require '/var/www/html/vendor/autoload.php';
    use App\Services\Fetch\Fixture;
    use App\Services\FetchManager;
    use App\Exceptions\MarretaException;
    use App\Enums\MarretaError;
    $manager = new FetchManager(new App\Services\Fetch\CurlFetchStrategy(), new App\Services\Fetch\WaybackFetchStrategy(), new App\Services\Fetch\BrowserFetchStrategy());
    $GLOBALS['browserEnabled'] = true;
    $failure = new MarretaException(MarretaError::HttpError);
    $cases = [
        [['wayback'=>'preferred'], ['fetchStrategies'=>'fetchFromWaybackMachine'], 'preferred', ['wayback']],
        [['wayback'=>$failure,'curl'=>'fallback'], ['fetchStrategies'=>'fetchFromWaybackMachine'], 'fallback', ['wayback','curl']],
        [['curl'=>'','wayback'=>$failure,'browser'=>'rendered'], [], 'rendered', ['curl','wayback','browser']],
        [['curl'=>'direct'], ['fetchStrategies'=>'unknown'], 'direct', ['curl']],
    ];
    foreach ($cases as [$results,$rules,$expected,$calls]) {
        Fixture::$calls=[];Fixture::$results=$results;
        if ($manager->fetch('https://example.org/article', $rules)!==$expected || Fixture::$calls!==$calls) {
            throw new RuntimeException('Preferred/cascade regression');
        }
    }
    $GLOBALS['browserEnabled']=false;
    Fixture::$calls=[];Fixture::$results=['curl'=>'direct'];
    if ($manager->fetch('https://example.org/article',['fetchStrategies'=>'fetchFromSelenium'])!=='direct' || Fixture::$calls!==['curl']) {
        throw new RuntimeException('Unavailable browser regression');
    }
    $GLOBALS['browserEnabled']=true;
    Fixture::$calls=[];Fixture::$results=['curl'=>$failure,'wayback'=>$failure,'browser'=>$failure];
    try {
        $manager->fetch('https://example.org/article',['fetchStrategies'=>'fetchFromWaybackMachine']);
        throw new RuntimeException('Exhausted cascade unexpectedly succeeded');
    } catch (MarretaException $e) {
        if (Fixture::$calls!==['wayback','curl','browser'] || !str_contains($e->additionalInfo(),'All configured retrieval strategies failed') || $e->getPrevious()!==$failure) {
            throw new RuntimeException('Exhausted cascade diagnostics regression');
        }
    }
    echo "Six preferred/fallback/error cases passed.\n";
}
