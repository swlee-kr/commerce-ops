<?php

use App\Http\Controllers\AlertController;
use App\Http\Controllers\DashboardController;
use App\Http\Controllers\JobController;
use App\Http\Controllers\SettlementController;
use App\Http\Controllers\UploadController;
use Illuminate\Support\Facades\Route;

Route::get('/', [DashboardController::class, 'index'])->name('dashboard');

Route::get('/settlements', [SettlementController::class, 'index'])->name('settlements.index');
Route::get('/settlements/export', [SettlementController::class, 'export'])->name('settlements.export');
Route::get('/deposits', [SettlementController::class, 'deposits'])->name('settlements.deposits');

Route::get('/alerts', [AlertController::class, 'index'])->name('alerts.index');
Route::post('/alerts/{id}/resolve', [AlertController::class, 'resolve'])->whereNumber('id')->name('alerts.resolve');
Route::post('/alerts/{id}/reopen', [AlertController::class, 'reopen'])->whereNumber('id')->name('alerts.reopen');

Route::get('/upload', [UploadController::class, 'create'])->name('upload.create');
Route::post('/upload', [UploadController::class, 'store'])->name('upload.store');

Route::get('/jobs', [JobController::class, 'index'])->name('jobs.index');
