// Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
// Stim 1.16.0's searches on a bare detector error model, for check_search.sh. Stim's Python reaches the
// hypergraph search and the SAT problems only through a circuit, so this calls the C++ functions themselves.
// Compiled from Stim's own source; nothing of it goes into RattleStim.
//
// Cases are read as `rattlestim search` reads them: an operation and its arguments separated by tabs, a newline
// written as `;`. One line of answer each; `error` where Stim throws.

#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "stim/dem/detector_error_model.h"
#include "stim/search/search.h"
#include "stim/search/sat/wcnf.h"

static std::string answer(const std::vector<std::string> &f) {
    const std::string &op = f[0];
    if (op == "shortg") {
        stim::DetectorErrorModel m(f[2].c_str());
        return stim::shortest_graphlike_undetectable_logical_error(m, f[1] == "1").str();
    }
    if (op == "shorth") {
        stim::DetectorErrorModel m(f[4].c_str());
        return stim::find_undetectable_logical_error(m, std::stoull(f[1]), std::stoull(f[2]), f[3] == "1").str();
    }
    if (op == "sats") {
        return stim::shortest_error_sat_problem(stim::DetectorErrorModel(f[1].c_str()));
    }
    if (op == "satl") {
        return stim::likeliest_error_sat_problem(stim::DetectorErrorModel(f[2].c_str()), std::stoi(f[1]));
    }
    std::cerr << "unknown case: " << op << "\n";
    exit(2);
}

int main() {
    std::string line;
    while (std::getline(std::cin, line)) {
        std::vector<std::string> fields;
        std::stringstream parts(line);
        std::string part;
        while (std::getline(parts, part, '\t')) {
            for (char &c : part) {
                if (c == ';') {
                    c = '\n';
                }
            }
            fields.push_back(part);
        }
        // A trailing empty argument is an empty model.
        if (!line.empty() && line.back() == '\t') {
            fields.push_back("");
        }
        std::string said;
        try {
            said = answer(fields);
        } catch (const std::exception &ex) {
            said = "error";
        }
        for (char &c : said) {
            if (c == '\n') {
                c = ';';
            }
        }
        std::cout << said << std::endl;
    }
    return 0;
}
