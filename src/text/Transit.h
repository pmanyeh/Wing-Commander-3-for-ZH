#pragma once
#include <string>

namespace wc {
inline bool roomTransition(const std::string& scene) {
    return scene=="lift" || scene=="sc_204" || scene=="sc_205";
}

// Classify the original game name, before movies.ini remaps it. The
// unlettered sc_NNN sequences include choices and need native fallback.
inline bool canSkipMissingBranch(const std::string& scene) {
    if (roomTransition(scene)) return true;
    return scene.size() >= 5 && scene.size() <= 7 &&
           scene.compare(0, 3, "sc_") == 0 &&
           scene[3] >= 'a' && scene[3] <= 'c' &&
           scene.find_first_not_of("0123456789", 4) == std::string::npos;
}

// Only the lift and the room entry/exit reels. Never consume a decision
// click, a jump sequence, or the click that started the transition.
class Transit {
    const int mode;
    bool released = false;
public:
    bool clicked = false;
    Transit(const std::string& scene, int preference)
        : mode(roomTransition(scene) ? preference : 0) {}
    bool skip() const { return mode == 2; }
    bool interactive() const { return mode == 1; }
    bool press(bool focused, bool down) {
        if (!focused || !down) released = focused;
        else if (interactive() && released) clicked = true;
        return clicked;
    }
};
}
