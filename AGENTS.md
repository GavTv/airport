# Project Guide

## Purpose

Telegram-бот для подписок на авиарейсы Ямала и уведомлений об изменении наличия и цены.

## Stack and commands

- Python 3.11+
- aiogram 3 for Telegram Bot API
- aiosqlite for local subscription storage
- Install dependencies: `python -m pip install -r requirements.txt`
- Run: `python -m ticketbot`

## Architecture

- Backend: `ticketbot/bot` handles Telegram interaction; `ticketbot/features` owns user workflows; `ticketbot/storage` persists subscriptions. Add a provider module under `ticketbot/providers` when the ticket-search integration is confirmed.
- Data flow: Telegram update → subscription handler → SQLite repository; planned monitor → ticket provider → notification handler.
- This project currently has no web frontend or CSS. FSD applies to frontend code; backend modules are organized by responsibility and feature.

## Project rules

- Keep secrets in `.env`, never in source control; `.env.example` documents variable names.
- Keep external booking-site requests inside `ticketbot/providers`.
- Do not claim ticket availability or price unless the provider returned current data.

## Run and verify

- Install: `python -m pip install -r requirements.txt`
- Run: `python -m ticketbot`

## Done means

- Subscription states and ownership are persisted correctly.
- Provider failures do not appear as sold-out results.
- Documentation matches the implemented behavior.
