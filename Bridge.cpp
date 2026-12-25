// SPDX-License-Identifier: GPL-3.0-or-later
// Native ABI used by MobileChess.Player.NativeOpponent. Searches are serialized
// by the managed gate. Stockfish's worker thread never calls managed code.
#include <algorithm>
#include <cmath>
#include <deque>
#include <memory>
#include <sstream>
#include <string>
#include <vector>

#include "attacks.h"
#include "engine.h"
#include "movegen.h"
#include "tune.h"
#include "uci.h"

namespace {
using namespace Stockfish;

struct Step {
    MoveType kind;
    int from, to = 0, role = 0;

    // En passant is identified by its pawn. For castling the only argument is
    // the wing (0 short, 1 long). Resolve both against the actual legal position.
    bool matches(Move move) const {
        if (kind != move.type_of()) return false;
        if (kind == CASTLING) return from == (move.to_sq() > move.from_sq() ? 0 : 1);
        if (from != move.from_sq()) return false;
        if (kind == EN_PASSANT) return true;
        return to == move.to_sq() && (kind != PROMOTION || role == move.promotion_type());
    }
};

struct Game {
    std::string start;
    std::vector<Step> line;
    int skill = 0;
    int milliseconds = 0;
    bool valid = false;
    bool newGame = true;
};

Game game;

void begin(const char* fen, double skill, double ms) noexcept {
    game.valid = false;
    game.line.clear();
    if (!fen || !std::isfinite(skill) || skill < -20 || skill > 20 ||
        !std::isfinite(ms) || ms < 1 || ms > 5000) return;
    try {
        // Composer permits longer move counters than the engine. Saturate
        // only the native copy, beyond any meaningful draw threshold.
        std::istringstream input(fen);
        std::string board, side, rights, ep, extra;
        int quiet, number;
        if (!(input >> board >> side >> rights >> ep >> quiet >> number) ||
            input >> extra || quiet < 0 || number < 1) return;
        game.start = board + " " + side + " " + rights + " " + ep + " "
                   + std::to_string(std::min(quiet, 32767)) + " "
                   + std::to_string(std::min(number, 50000));
        // The existing slider has 41 values. Stockfish 19 has 21 discrete levels.
        game.skill = static_cast<int>((skill + 20) / 2);
        game.milliseconds = static_cast<int>(ms);
        game.newGame = true;
        game.valid = true;
    } catch (...) { game.valid = false; }
}

void append(Step step) noexcept {
    if (!game.valid) return;
    try { game.line.push_back(step); }
    catch (...) { game.valid = false; }
}

class Computer {
    std::string reply;
    Engine engine;

public:
    Computer() {
        Tune::init(engine.get_options());
        engine.set_on_start([] {});
        engine.set_on_iter([](const auto&) {});
        engine.set_on_update_full([](const auto&) {});
        engine.set_on_update_no_moves([](const auto&) {});
        engine.set_on_verify_network([](std::string_view) {});
        engine.set_on_bestmove([this](std::string_view best, std::string_view) {
            reply.assign(best.data(), best.size());
        });
    }

    int choose() {
        // The engine takes ownership of its state chain during search. Rebuild
        // from the original FEN and full played line so repetition, castling
        // rights and en passant survive rewind, branching and save restoration.
        Position board;
        std::deque<StateInfo> states(1);
        if (board.set(game.start, false, &states.back())) return 0;
        std::vector<std::string> moves;
        moves.reserve(game.line.size());
        for (const Step& step : game.line) {
            Move found = Move::none();
            for (Move move : MoveList<LEGAL>(board)) {
                if (step.matches(move)) { found = move; break; }
            }
            if (!found.is_ok()) return 0;
            moves.push_back(UCIEngine::move(found));
            states.emplace_back();
            board.do_move(found, states.back());
        }
        if (!MoveList<LEGAL>(board).size()) return 0;
        if (game.newGame) {
            engine.search_clear();
            std::istringstream strength("name Skill Level value " + std::to_string(game.skill));
            engine.get_options().setoption(strength);
            game.newGame = false;
        }
        if (engine.set_position(game.start, moves)) return 0;
        reply.clear();
        Search::LimitsType limits;
        limits.movetime = game.milliseconds;
        limits.startTime = now();
        engine.go(limits);
        engine.wait_for_search_finished();
        // Preserve the native 16-bit layout, including the rook destination
        // for castling. Unity independently matches this against its legal list.
        return UCIEngine::to_move(board, reply).raw();
    }
};

std::unique_ptr<Computer> computer;

Computer& sharedComputer() {
    static const bool initialized = [] { Attacks::init(); Position::init(); return true; }();
    (void)initialized;
    if (!computer) computer = std::make_unique<Computer>();
    return *computer;
}
} // namespace

#if defined(_WIN32)
#define CHESS_API extern "C" __declspec(dllexport)
#else
#define CHESS_API extern "C" __attribute__((visibility("default")))
#endif
CHESS_API void cpp_init_stockfish(double skill, double ms) noexcept { begin(Stockfish::StartFEN, skill, ms); }
CHESS_API void cpp_init_custom_stockfish(double skill, double ms, const char* fen) noexcept { begin(fen, skill, ms); }
CHESS_API void cpp_call_move(int from, int to) noexcept { append({Stockfish::NORMAL, from, to}); }
CHESS_API void cpp_promotion_move(int from, int to, int type) noexcept { append({Stockfish::PROMOTION, from, to, type}); }
CHESS_API void cpp_enpassant_move(int from) noexcept { append({Stockfish::EN_PASSANT, from}); }
CHESS_API void cpp_castle_move(int wing) noexcept { append({Stockfish::CASTLING, wing}); }
CHESS_API void cpp_undo_move() noexcept {
    if (!game.line.empty()) game.line.pop_back();
}
CHESS_API void cpp_release_stockfish() noexcept {
    // NativeOpponent holds its gate, so no search can reference this instance.
    computer.reset();
    game = Game{};
}
CHESS_API int cpp_search_move() noexcept {
    if (!game.valid) return 0;
    try { return sharedComputer().choose(); }
    catch (...) { game.valid = false; return 0; }
}
