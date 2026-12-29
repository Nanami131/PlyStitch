#include "vc/core/util/InpaintSurface.hpp"
#include <opencv2/core.hpp>

#ifndef KOITER
extern "C" int original(float* input, int h, int w) {
    cv::setNumThreads(1);
    cv::Mat_<cv::Vec3f> grid(h,w,reinterpret_cast<cv::Vec3f*>(input));
    return vc::core::util::inpaintSurfaceHoles(grid);
}
#else
extern "C" int koiter(float* input, int h, int w) {
    cv::setNumThreads(1);
    cv::Mat_<cv::Vec3f> grid(h,w,reinterpret_cast<cv::Vec3f*>(input));
    return vc::core::util::inpaintSurfaceHolesKoiter(grid);
}
#endif
