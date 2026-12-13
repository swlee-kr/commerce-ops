<?php

namespace App\Http\Middleware;

use Closure;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Log;
use Illuminate\Support\Facades\RateLimiter;
use Symfony\Component\HttpFoundation\Response;

/**
 * 관리자 화면 전체에 로그인(HTTP Basic)을 요구합니다.
 *
 * - ADMIN_PASSWORD 가 없으면 아무도 들어오지 못합니다 (fail closed).
 * - 비밀번호는 평문 또는 password_hash() 결과(bcrypt/argon2) 둘 다 받습니다.
 * - 같은 IP에서 1분에 10번 넘게 틀리면 잠시 막습니다.
 * - 로그인한 사용자 이름은 request attribute 'admin_user' 로 넘겨 처리 기록에 남깁니다.
 */
class AdminAuth
{
    private const MAX_FAILURES_PER_MINUTE = 10;

    public function handle(Request $request, Closure $next): Response
    {
        $expectedUser = (string) config('app.admin_user');
        $expectedPassword = (string) config('app.admin_password');
        if ($expectedPassword === '') {
            return response('관리자 비밀번호(ADMIN_PASSWORD)가 설정되지 않아 접속을 막았습니다.', 503);
        }

        $key = 'admin-login:'.$request->ip();
        if (RateLimiter::tooManyAttempts($key, self::MAX_FAILURES_PER_MINUTE)) {
            return response('로그인 시도가 너무 많습니다. 잠시 후 다시 시도하세요.', 429,
                ['Retry-After' => (string) RateLimiter::availableIn($key)]);
        }

        $user = (string) $request->getUser();
        $password = (string) $request->getPassword();
        $userOk = hash_equals($expectedUser, $user);
        $passwordOk = str_starts_with($expectedPassword, '$')
            ? password_verify($password, $expectedPassword)
            : hash_equals($expectedPassword, $password);

        if (! ($userOk && $passwordOk)) {
            if ($user !== '') {
                RateLimiter::hit($key, 60);
                Log::warning('admin login failed', ['ip' => $request->ip(), 'user' => mb_substr($user, 0, 64)]);
            }

            return response('로그인이 필요합니다.', 401, ['WWW-Authenticate' => 'Basic realm="commerce-ops", charset="UTF-8"']);
        }

        RateLimiter::clear($key);
        $request->attributes->set('admin_user', $user);

        return $next($request);
    }
}
