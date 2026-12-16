#include "chm-dither.hpp"
#include <charconv>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <iterator>
#include <limits>
#include <string>
#include <vector>
namespace {
bool parse_dimension(const char* text, std::size_t& value) {
    const std::string input(text ? text : "");
    unsigned long long parsed = 0;
    const auto result = std::from_chars(input.data(), input.data() + input.size(), parsed);
    if (result.ec != std::errc{} || result.ptr != input.data() + input.size() ||
        parsed == 0 || parsed > std::numeric_limits<std::size_t>::max()) return false;
    value = static_cast<std::size_t>(parsed);
    return true;
}
int self_test() {
    const std::uint8_t source[] = {0x00,0x00, 0x00,0x7c, 0xe0,0x03, 0x1f,0x00, 0xff,0x7f};
    std::uint8_t output[5]{};
    std::string error;
    if (!chimera::graphics::dither_rgb555_to_rgb332(source,sizeof(source),sizeof(source),
        output,sizeof(output),sizeof(output),5,1,&error)) {
        std::cerr << "self-test conversion failed: " << error << '\n'; return 2;
    }
    const std::uint8_t expected[] = {0x00,0xe0,0x1c,0x03,0xff};
    for (std::size_t i=0;i<sizeof(expected);++i) if(output[i]!=expected[i]) {
        std::cerr << "self-test pixel mismatch at " << i << '\n'; return 3;
    }
    std::uint8_t r=0,g=0,b=0;
    chimera::graphics::rgb332_to_rgb888(0xe0,r,g,b);
    if(r!=255 || g!=0 || b!=0) return 4;
    if(chimera::graphics::dither_rgb555_to_rgb332(source,sizeof(source),1,
        output,sizeof(output),5,5,1,&error)) return 5;
    std::cout << "RGB555 to RGB332 ordered dither self-test: PASS\n";
    return 0;
}
}
int main(int argc,char** argv) {
    if(argc==2 && std::string(argv[1])=="--self-test") return self_test();
    if(argc!=5) {
        std::cerr << "Usage: chm-dither INPUT.rgb555 OUTPUT.rgb332 WIDTH HEIGHT\n"
                     "       chm-dither --self-test\n"; return 64;
    }
    std::size_t width=0,height=0;
    if(!parse_dimension(argv[3],width)||!parse_dimension(argv[4],height)||
       width>std::numeric_limits<std::size_t>::max()/2U||
       height>std::numeric_limits<std::size_t>::max()/(width*2U)) {
        std::cerr << "Invalid or overflowing image dimensions\n"; return 64;
    }
    std::ifstream input(argv[1],std::ios::binary);
    if(!input){std::cerr<<"Cannot open input: "<<argv[1]<<'\n';return 2;}
    std::vector<std::uint8_t> source((std::istreambuf_iterator<char>(input)),{});
    std::vector<std::uint8_t> destination(width*height);
    std::string error;
    if(!chimera::graphics::dither_rgb555_to_rgb332(source.data(),source.size(),width*2U,
       destination.data(),destination.size(),width,width,height,&error)) {
        std::cerr<<"Conversion failed: "<<error<<'\n';return 2;
    }
    std::ofstream output(argv[2],std::ios::binary|std::ios::trunc);
    if(!output){std::cerr<<"Cannot open output: "<<argv[2]<<'\n';return 2;}
    output.write(reinterpret_cast<const char*>(destination.data()),
                 static_cast<std::streamsize>(destination.size()));
    if(!output){std::cerr<<"Failed while writing output\n";return 2;}
    std::cout<<"converted "<<width<<"x"<<height<<" RGB555 pixels to RGB332 indices ("
             <<destination.size()<<" bytes)\n";
    return 0;
}
